#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
// Upstream native Atlas persistence implementation is compiled directly from
// the pinned Faust-S/Atlas checkout. This is ONE store implementation, not a fork.
include!(concat!(env!("OUT_DIR"), "/atlas_native.rs"));

// Original IWXA Setup Core selects the user data directory at installation.
// Keep all Center-owned Atlas, preparation and T3 identities under that root;
// never store an X25519 DPAPI identity inside the Atlas block store.
// Only registered locations of the two known IWXA products are accepted.
// Paths come from the original Setup Core HKCU record, never from WebView IPC.
#[cfg(windows)]
fn setup_core_registered_path(product:&str,field:&str)->Result<Option<PathBuf>,String>{
    use std::{ffi::OsString, os::windows::ffi::OsStringExt};
    use windows_sys::Win32::Foundation::{ERROR_FILE_NOT_FOUND,ERROR_PATH_NOT_FOUND};
    use windows_sys::Win32::System::Registry::{RegGetValueW,HKEY_CURRENT_USER,RRF_RT_REG_SZ};
    if !matches!((product,field),
        ("iwxa.admin-center","DataLocation")|
        ("iwxa.atlas","DataLocation")|
        ("iwxa.atlas","InstallLocation")){
        return Err("SETUP_CORE_LOCATION_NOT_SUPPORTED".into());
    }
    let key:Vec<u16>=format!("Software\\IWXA\\SetupCore\\Products\\{product}\0")
        .encode_utf16().collect();
    let name:Vec<u16>=format!("{field}\0").encode_utf16().collect();
    let mut bytes=0_u32;
    let status=unsafe{RegGetValueW(HKEY_CURRENT_USER,key.as_ptr(),name.as_ptr(),
        RRF_RT_REG_SZ,std::ptr::null_mut(),std::ptr::null_mut(),&mut bytes)};
    if status==ERROR_FILE_NOT_FOUND||status==ERROR_PATH_NOT_FOUND{return Ok(None);}
    if status!=0||bytes<4||bytes>32768||bytes%2!=0 {
        return Err("SETUP_CORE_REGISTERED_LOCATION_INVALID".into());
    }
    let mut wide=vec![0_u16;bytes as usize/2];
    let status=unsafe{RegGetValueW(HKEY_CURRENT_USER,key.as_ptr(),name.as_ptr(),
        RRF_RT_REG_SZ,std::ptr::null_mut(),wide.as_mut_ptr().cast(),&mut bytes)};
    if status!=0||bytes<4||bytes%2!=0{
        return Err("SETUP_CORE_REGISTERED_LOCATION_READ_FAILED".into());
    }
    let count=bytes as usize/2;
    if count>wide.len()||count<2||wide[count-1]!=0{
        return Err("SETUP_CORE_REGISTERED_LOCATION_INVALID".into());
    }
    let path=PathBuf::from(OsString::from_wide(&wide[..count-1]));
    if !path.is_absolute()||path.as_os_str().is_empty(){
        return Err("SETUP_CORE_REGISTERED_LOCATION_NOT_ABSOLUTE".into());
    }
    Ok(Some(path))
}
#[cfg(windows)]
fn center_setup_core_data_root()->Result<Option<PathBuf>,String>{
    setup_core_registered_path("iwxa.admin-center","DataLocation")
}
fn center_product_data_root(app:&AppHandle)->Result<PathBuf,String>{
    #[cfg(windows)]
    if let Some(selected)=center_setup_core_data_root()?{return Ok(selected);}
    app.path().app_local_data_dir()
        .map_err(|_|"CENTER_PRODUCT_DATA_LOCATION_UNAVAILABLE".into())
}
fn center_owned_atlas_root(app:&AppHandle)->Result<PathBuf,String>{
    Ok(center_product_data_root(app)?.join("atlas-store-v1"))
}

// The current Center organisation ID is a local scope selector, not proof of
// organisational access. T3 host admission must gate production activation.
fn center_atlas_root_under(base: &Path, organization_id: &str) -> Result<PathBuf, String> {
    if organization_id.is_empty() || organization_id.len() > 100
        || !organization_id.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_') {
        return Err("Недопустимый идентификатор организации".into());
    }
    Ok(base.join("organizations").join(organization_id))
}
fn center_atlas_root(app: &AppHandle, organization_id: &str) -> Result<PathBuf, String> {
    center_atlas_root_under(&center_owned_atlas_root(app)?, organization_id)
}

// Resolve only the fixed, same-user Atlas Desktop data root. The caller never
// supplies a path; this adapter cannot browse arbitrary filesystem content.
fn center_public_atlas_root_under(center_app_data: &Path) -> Result<PathBuf, String> {
    if center_app_data.file_name().and_then(|name| name.to_str())
        != Some("ru.iwxa.admin-center") {
        return Err("ATLAS_PUBLIC_APP_SCOPE_INVALID".into());
    }
    let parent = center_app_data.parent().ok_or("ATLAS_PUBLIC_BASE_NOT_FOUND")?;
    Ok(parent.join("ru.iwxa.atlas").join("atlas-store-v1"))
}
// Atlas 0.6 Setup Core can use a non-default data directory. Read its
// registered owner location rather than silently opening an outdated copy.
fn center_public_atlas_root(app:&AppHandle)->Result<PathBuf,String>{
    let local=app.path().app_local_data_dir()
        .map_err(|_|"ATLAS_PUBLIC_BASE_NOT_FOUND")?;
    let fallback=center_public_atlas_root_under(&local)?;
    #[cfg(windows)]
    if let Some(owned)=setup_core_registered_path("iwxa.atlas","DataLocation")?{
        return Ok(owned.join("atlas-store-v1"));
    }
    Ok(fallback)
}
fn center_public_atlas_open_root(root: &Path) -> Result<OpenResult, String> {
    if !root.join("head.json").is_file() {
        return Err("ATLAS_PUBLIC_SOURCE_NOT_FOUND".into());
    }
    // Canonical Atlas shared-lock reader. This never creates directories,
    // lock files or project blocks in the Atlas Desktop owner store.
    let value = read_root_readonly(root)?;
    if value.needs_confirmation {
        return Err("ATLAS_PUBLIC_RECOVERY_REQUIRED".into());
    }
    Ok(value)
}
#[tauri::command]
fn center_atlas_public_open(app: AppHandle) -> Result<OpenResult, String> {
    center_public_atlas_open_root(&center_public_atlas_root(&app)?)
}

// The original Atlas implementation resolves the exact retained edition,
// guarded by the generation of the already observed native head.
#[tauri::command]
fn center_atlas_public_revision(app:AppHandle,expected_generation:String,revision:u64)
    ->Result<Option<OpenResult>,String>{
    read_revision_readonly(&center_public_atlas_root(&app)?,&expected_generation,revision)
}

fn center_atlas_open_root(root: &Path) -> Result<OpenResult, String> {
    // Opening an as-yet empty organization must create its Atlas root first,
    // just as the original Atlas application does before its first read.
    let _guard = lock(root)?;
    load_root(root)
}

#[tauri::command]
fn center_atlas_open(app: AppHandle, organization_id: String) -> Result<OpenResult, String> {
    center_atlas_open_root(&center_atlas_root(&app, &organization_id)?)
}

#[tauri::command]
fn center_atlas_commit(
    app: AppHandle, organization_id: String, expected_generation: String, snapshot: Value,
) -> Result<WriteResult, String> {
    // Native CAS, immutable project blocks, history, and integrity checks are
    // performed by the original Atlas commit_root implementation.
    commit_root(&center_atlas_root(&app, &organization_id)?, &expected_generation, snapshot)
}

// Export only the selected Center preparation root through the original
// Atlas IWXA writer. Never write into the installed Atlas portfolio here.
#[tauri::command]
fn center_atlas_export_iwxa(
    app:AppHandle,organization_id:String,expected_generation:String,archive_base64:String
)->Result<Option<String>,String>{
    let root=center_atlas_root(&app,&organization_id)?;
    export_iwxa_from_root(&app,&root,&expected_generation,&archive_base64)
}

// Preparation drafts are explicitly NOT organizational records, grants,
// credentials or a backup. Existing Atlas atomic file publication is reused;
// authoritative organization state will be migrated only through T3 Store.
const CENTER_DRAFT_LIMIT: usize = 8 * 1024 * 1024;
// Original T3 access-control/iwxa-package.mjs supports 32 MiB IWXA archives.
// File carriers stay opaque here; signatures are checked only by T3 receive().
const CENTER_IWXA_CARRIER_LIMIT: usize = 32 * 1024 * 1024;
fn center_draft_root(app: &AppHandle) -> Result<PathBuf, String> {
    Ok(center_owned_atlas_root(app)?.join("preparation"))
}
fn center_draft_validate(content: &str) -> Result<(), String> {
    if content.len() > CENTER_DRAFT_LIMIT {
        return Err("Черновик превышает допустимый размер".into());
    }
    let parsed: Value = serde_json::from_str(content)
        .map_err(|_| "Файл черновика повреждён".to_string())?;
    if parsed.get("format").and_then(Value::as_str) != Some("iwxa.admin-center.draft")
        || parsed.get("version").and_then(Value::as_u64) != Some(1)
        || !parsed.get("organizations").is_some_and(Value::is_array) {
        return Err("Это не файл черновиков Admin Center".into());
    }
    Ok(())
}
fn center_draft_save_root(root: &Path, content: &str) -> Result<(), String> {
    center_draft_validate(content)?;
    let _guard = lock(root)?;
    publish(root, &root.join("draft.json"), content.as_bytes())
}
fn center_draft_read_root(root: &Path) -> Result<Option<String>, String> {
    let _guard = lock(root)?;
    let path = root.join("draft.json");
    if !path.exists() { return Ok(None); }
    let bytes = read_limited(&path)?;
    if bytes.len() > CENTER_DRAFT_LIMIT {
        return Err("Сохранённый черновик превышает допустимый размер".into());
    }
    let content = String::from_utf8(bytes)
        .map_err(|_| "Сохранённый черновик повреждён".to_string())?;
    center_draft_validate(&content)?;
    Ok(Some(content))
}
#[tauri::command]
fn center_draft_save_local(app: AppHandle, content: String) -> Result<bool, String> {
    center_draft_save_root(&center_draft_root(&app)?, &content)?;
    Ok(true)
}
#[tauri::command]
fn center_draft_read_local(app: AppHandle) -> Result<Option<String>, String> {
    center_draft_read_root(&center_draft_root(&app)?)
}

// The manual JSON file is a preparation-draft export, never a corporate
// backup. Reuse its existing validator and read back the exact selected file.
fn center_draft_export_file(path: &Path, content: &str) -> Result<(), String> {
    center_draft_validate(content)?;
    // Original Atlas atomic publication writes and synchronizes a temporary
    // file alongside the chosen destination before replacing an existing copy.
    let parent=path.parent().ok_or("Каталог для экспорта не найден")?;
    publish(parent, path, content.as_bytes())?;
    let exported = center_draft_import_file(path)?;
    if exported != content {
        return Err("Экспортированный черновик отличается от исходного".into());
    }
    Ok(())
}
fn center_draft_import_file(path: &Path) -> Result<String, String> {
    let size = std::fs::metadata(path).map_err(|e| e.to_string())?.len();
    if size == 0 || size > CENTER_DRAFT_LIMIT as u64 {
        return Err("Файл черновиков превышает допустимый размер или пуст".into());
    }
    let content = std::fs::read_to_string(path).map_err(|e| e.to_string())?;
    center_draft_validate(&content)?;
    Ok(content)
}
#[tauri::command]
fn save_draft_file(content: String) -> Result<bool, String> {
    center_draft_validate(&content)?;
    let path = rfd::FileDialog::new()
        .add_filter("JSON", &["json"])
        .set_file_name("admin-center-draft.json")
        .save_file();
    match path {
        Some(path) => center_draft_export_file(&path, &content).map(|_| true),
        None => Ok(false),
    }
}
#[tauri::command]
fn open_draft_file() -> Result<Option<String>, String> {
    let path = rfd::FileDialog::new().add_filter("JSON", &["json"]).pick_file();
    match path {
        Some(path) => center_draft_import_file(&path).map(Some),
        None => Ok(None),
    }
}

// Only a native file chooser / byte-for-byte transfer for an already issued
// T3 carrier. No signing, trusted-key inspection, permission or issuance.
// Those remain exclusively with the original interop/runtime.mjs:taskBytes().
fn center_iwxa_carrier_validate(bytes: &[u8]) -> Result<(), String> {
    if bytes.is_empty() || bytes.len() > CENTER_IWXA_CARRIER_LIMIT {
        return Err("Неподдерживаемый размер подписанного пакета IWXA".into());
    }
    Ok(())
}
// Keep the complete signed Task revision in the proposed filename to avoid
// confusing older and newer exported carriers. This is not verification.
fn center_iwxa_carrier_file_name(task_revision_id: &str) -> Result<String, String> {
    if task_revision_id.len() != 64 || !task_revision_id.bytes().all(|b|
        b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("Недопустимая редакция подписанного поручения".into());
    }
    Ok(format!("task-{task_revision_id}.iwxa"))
}
// Select a received .iwxa carrier without parsing or trusting it.
 // This bound is the same as CEN03's existing receive() transport limit;
 // signature, recipient, causal and revision checks belong to T3 only.
fn center_iwxa_carrier_read(path: &Path) -> Result<Vec<u8>, String> {
    let size = std::fs::metadata(path).map_err(|e| e.to_string())?.len();
    if size == 0 || size > CENTER_IWXA_CARRIER_LIMIT as u64 {
        return Err("Неподдерживаемый размер пакета IWXA".into());
    }
    let bytes = std::fs::read(path).map_err(|e| e.to_string())?;
    center_iwxa_carrier_validate(&bytes)?;
    Ok(bytes)
}
// A successful export requires readback of those same opaque carrier bytes.
// Signature, recipient and authorization validation remain with original T3.
fn center_iwxa_carrier_write(path: &Path, bytes: &[u8]) -> Result<(), String> {
    center_iwxa_carrier_validate(bytes)?;
    let parent=path.parent().ok_or("Каталог для пакета IWXA не найден")?;
    publish(parent, path, bytes)?;
    if center_iwxa_carrier_read(path)?.as_slice() != bytes {
        return Err("Записанный пакет IWXA не совпадает с исходным".into());
    }
    Ok(())
}
#[tauri::command]
fn center_open_iwxa_file() -> Result<Option<Vec<u8>>, String> {
    let path = rfd::FileDialog::new()
        .add_filter("IWXA", &["iwxa"])
        .pick_file();
    match path {
        Some(path) => center_iwxa_carrier_read(&path).map(Some),
        None => Ok(None),
    }
}
#[tauri::command]
fn center_save_iwxa_file(bytes: Vec<u8>, task_revision_id: String) -> Result<bool, String> {
    center_iwxa_carrier_validate(&bytes)?;
    let file_name = center_iwxa_carrier_file_name(&task_revision_id)?;
    let path = rfd::FileDialog::new()
        .add_filter("IWXA", &["iwxa"])
        .set_file_name(&file_name)
        .save_file();
    match path {
        Some(path) => center_iwxa_carrier_write(&path, &bytes).map(|_| true),
        None => Ok(false),
    }
}

// A user-selected UNSIGNED request goes to the existing IWXA Publisher
// TEST issuer. No license, key, org grant, entitlement or new file format is
// created by Admin Center. Publisher and the original T3 validate it again.
const CEN04_UNSIGNED_TEST_REQUEST_LIMIT:usize=32*1024;
fn center_unsigned_publisher_request_validate(content:&str)->Result<(),String>{
    if content.is_empty()||content.len()>CEN04_UNSIGNED_TEST_REQUEST_LIMIT{
        return Err("CEN04_PUBLISHER_REQUEST_SIZE_INVALID".into());
    }
    let record:Value=serde_json::from_str(content)
        .map_err(|_|"CEN04_PUBLISHER_REQUEST_JSON_INVALID")?;
    let object=record.as_object().ok_or("CEN04_PUBLISHER_REQUEST_FIELDS_INVALID")?;
    let required=["schema","kind","requestId","requestedAt","environment",
        "subject","product","featureIds","termDays","seats","status"];
    if object.len()!=required.len() ||
       required.iter().any(|field|!object.contains_key(*field)) ||
       record["schema"]!="IWXA_PUBLISHER_TEST_LICENSE_REQUEST/1" ||
       record["kind"]!="TEST_LICENSE_REQUEST" ||
       record["environment"]!="TEST" ||
       record["status"]!="UNSIGNED_REQUEST" ||
       record["subject"]["type"]!="ORGANIZATION" ||
       record["product"]["id"]!="IWXA_ADMIN_CENTER" ||
       record["requestId"].as_str().is_none_or(str::is_empty) ||
       record["subject"]["id"].as_str().is_none_or(str::is_empty) ||
       record["subject"]["name"].as_str().is_none_or(str::is_empty) ||
       record["product"]["version"].as_str().is_none_or(str::is_empty) ||
       record["requestedAt"].as_str().is_none_or(str::is_empty) ||
       record["featureIds"].as_array().is_none_or(|xs|xs.is_empty()) ||
       record["seats"].as_u64().is_none_or(|v|v<1||v>10000) ||
       record["termDays"].as_u64().is_none_or(|v|v<1||v>3650){
        return Err("CEN04_PUBLISHER_REQUEST_PROFILE_INVALID".into());
    }
    Ok(())
}
fn center_unsigned_publisher_request_write(path:&Path,content:&str)->Result<(),String>{
    center_unsigned_publisher_request_validate(content)?;
    if path.extension().and_then(|v|v.to_str())!=Some("json") {
        return Err("CEN04_PUBLISHER_REQUEST_EXTENSION_INVALID".into());
    }
    let folder=path.parent().ok_or("CEN04_PUBLISHER_REQUEST_FOLDER_INVALID")?;
    if !folder.is_dir(){return Err("CEN04_PUBLISHER_REQUEST_FOLDER_INVALID".into());}
    let mut output=std::fs::OpenOptions::new().write(true).create_new(true)
        .open(path).map_err(|_|"CEN04_PUBLISHER_REQUEST_DESTINATION_UNAVAILABLE".to_string())?;
    let written=(||->Result<(),String>{
        std::io::Write::write_all(&mut output,content.as_bytes())
            .map_err(|_|"CEN04_PUBLISHER_REQUEST_WRITE_FAILED")?;
        output.sync_all().map_err(|_|"CEN04_PUBLISHER_REQUEST_SYNC_FAILED")?;
        let verified=std::fs::read_to_string(path)
            .map_err(|_|"CEN04_PUBLISHER_REQUEST_READBACK_FAILED")?;
        if verified!=content{return Err("CEN04_PUBLISHER_REQUEST_READBACK_MISMATCH".into());}
        Ok(())
    })();
    if written.is_err(){let _=std::fs::remove_file(path);}
    written
}
#[tauri::command]
fn center_export_publisher_test_request(content:String,suggested_file_name:String)
    ->Result<bool,String>{
    if !suggested_file_name.starts_with("iwxa-test-license-request-") ||
       !suggested_file_name.ends_with(".json") ||
       suggested_file_name.len()>110 ||
       suggested_file_name.bytes().any(|c|!c.is_ascii_alphanumeric()&&c!=b'-'&&c!=b'.'){
        return Err("CEN04_PUBLISHER_REQUEST_FILENAME_INVALID".into());
    }
    center_unsigned_publisher_request_validate(&content)?;
    let selected=rfd::FileDialog::new()
        .set_title("Admin Center — передать неподписанный запрос Publisher")
        .add_filter("JSON",&["json"]).set_file_name(&suggested_file_name).save_file();
    match selected {
        Some(file)=>center_unsigned_publisher_request_write(&file,&content).map(|_|true),
        None=>Ok(false)
    }
}

#[path="../../native/t3_product_component.rs"]
mod t3_product_component;
mod t3_consumer;
mod cen03_native;
#[path="../../native/t3_age_transport.rs"]
mod t3_age_transport;
// T3 identities belong to the application's own data namespace, NOT to the
// canonical Atlas project block store included by Center for draft work.
fn center_age_root_under(app_data:&Path)->PathBuf{
    app_data.join("t3-age")
}
fn center_age_data_root(app:&AppHandle)->Result<PathBuf,String>{
    let base=center_product_data_root(app)?;
    Ok(center_age_root_under(&base))
}
// File choosers and the external T3 age process must not block WebView IPC.
#[tauri::command]
async fn center_age_status(app:AppHandle)->Result<Value,String>{
    tauri::async_runtime::spawn_blocking(move||
        t3_age_transport::status(&app,&center_age_data_root(&app)?))
        .await.map_err(|_|"CENTER_AGE_WORKER_FAILED".to_string())?
}
#[tauri::command]
async fn center_age_create_recipient(app:AppHandle)->Result<Value,String>{
    tauri::async_runtime::spawn_blocking(move||
        t3_age_transport::create_recipient(&app,&center_age_data_root(&app)?))
        .await.map_err(|_|"CENTER_AGE_WORKER_FAILED".to_string())?
}
#[tauri::command]
async fn center_age_inspect(app:AppHandle)->Result<Option<Value>,String>{
    let Some(source)=t3_age_transport::choose_inspect() else{return Ok(None)};
    tauri::async_runtime::spawn_blocking(move||
        t3_age_transport::inspect_source(&app,&center_age_data_root(&app)?,&source))
        .await.map_err(|_|"CENTER_AGE_WORKER_FAILED".to_string())?.map(Some)
}
#[tauri::command]
async fn center_age_encrypt(app:AppHandle,recipients:String)->Result<Option<Value>,String>{
    let Some((source,target))=t3_age_transport::choose_encrypt(&recipients)? else{return Ok(None)};
    tauri::async_runtime::spawn_blocking(move||
        t3_age_transport::encrypt_selected(&app,&center_age_data_root(&app)?,
            &source,&target,&recipients))
        .await.map_err(|_|"CENTER_AGE_WORKER_FAILED".to_string())?.map(Some)
}
#[tauri::command]
async fn center_age_decrypt(app:AppHandle)->Result<Option<Value>,String>{
    let Some((source,target))=t3_age_transport::choose_decrypt()? else{return Ok(None)};
    tauri::async_runtime::spawn_blocking(move||
        t3_age_transport::decrypt_source(&app,&center_age_data_root(&app)?,&source,&target))
        .await.map_err(|_|"CENTER_AGE_WORKER_FAILED".to_string())?.map(Some)
}


mod cen05_host;

// One native exit path drains the original T3 owner while the event loop is
// still available. A window close request by itself is NOT consent to discard.
fn finish_native_close(app:AppHandle){
    if !app.state::<cen03_native::NativeClose>().begin(){return;}
    tauri::async_runtime::spawn_blocking(move||{
        cen03_native::release_original_owner_on_native_close(&app);
        app.exit(0);
    });
}
#[tauri::command]
fn center_native_close_ready(window:tauri::Window)->Result<(),String>{
    if window.label()!="main"{return Err("CENTER_CLOSE_WINDOW_INVALID".into());}
    window.app_handle().state::<cen03_native::NativeClose>().mark_ui_ready();
    Ok(())
}
#[tauri::command]
fn center_finish_native_close(window:tauri::Window)->Result<(),String>{
    if window.label()!="main"{return Err("CENTER_CLOSE_WINDOW_INVALID".into());}
    finish_native_close(window.app_handle().clone());
    Ok(())
}
fn request_native_close(app:AppHandle){
    use tauri::Emitter as _;
    let state=app.state::<cen03_native::NativeClose>();
    if state.closing(){return;}
    if state.ui_ready()&&app.emit("center-close-requested",()).is_ok(){return;}
    // Early boot or event-dispatch failure: never assume the draft is clean.
    // Native fallback keeps even a failed UI closable after explicit consent.
    if !state.begin_fallback(){return;}
    tauri::async_runtime::spawn_blocking(move||{
        let accepted=rfd::MessageDialog::new()
            .set_title("IWXA Admin Center")
            .set_description("Интерфейс пока недоступен. Закрыть программу без сохранения?")
            .set_level(rfd::MessageLevel::Warning)
            .set_buttons(rfd::MessageButtons::YesNo)
            .show()==rfd::MessageDialogResult::Yes;
        app.state::<cen03_native::NativeClose>().end_fallback();
        if accepted{finish_native_close(app);}
    });
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(std::sync::Mutex::new(cen05_host::Session::default()))
        .manage(std::sync::Mutex::new(cen03_native::Session::default()))
        .manage(cen03_native::NativeClose::default())
        .on_window_event(|window,event|{
            use tauri::Manager as _;
            if window.label()!="main"{return;}
            if let tauri::WindowEvent::CloseRequested{api,..}=event{
                api.prevent_close();
                request_native_close(window.app_handle().clone());
            }
        })
        .invoke_handler(tauri::generate_handler![
            center_native_close_ready, center_finish_native_close,
            save_draft_file, open_draft_file, center_save_iwxa_file, center_open_iwxa_file,
            center_export_publisher_test_request,
            center_draft_save_local, center_draft_read_local, center_atlas_open, center_atlas_commit, center_atlas_public_open, center_atlas_public_revision, center_atlas_export_iwxa,
            cen05_host::center_u04_open, cen05_host::center_u04_activate,
            cen05_host::center_u04_return, cen05_host::center_u04_detach,
            t3_consumer::center_cen04_t3_enroll,
            t3_consumer::center_cen04_t3_capabilities,
            t3_consumer::center_cen04_t3_read, t3_consumer::center_cen04_t3_import,
            t3_consumer::center_cen04_t3_import_age,
            t3_consumer::center_cen04_corporate_verify_carrier,
            t3_consumer::center_cen04_corporate_t3_enroll,
            t3_consumer::center_cen04_corporate_t3_capabilities,
            t3_consumer::center_cen04_corporate_t3_read,
            t3_consumer::center_cen04_corporate_t3_receive,
            cen03_native::center_corporate_state,
            cen03_native::center_management_holder_open,
            cen03_native::center_management_holder_state,
            cen03_native::center_management_holder_queue,
            cen03_native::center_management_holder_task,
            cen03_native::center_management_holder_document,
            cen03_native::center_management_holder_result,
            cen03_native::center_management_holder_workspace,
            cen03_native::center_management_holder_close,
            cen03_native::center_corporate_signed_workspace_status,
            cen03_native::center_corporate_open_signed_workspace,
            cen03_native::center_corporate_hide_signed_workspace,
            cen03_native::center_corporate_show_signed_workspace,
            cen03_native::center_corporate_close_signed_workspace,
            cen03_native::center_corporate_enroll,
            cen03_native::center_corporate_action,
            cen03_native::center_corporate_age_status,
            cen03_native::center_corporate_age_create_recipient,
            center_age_status,center_age_create_recipient,center_age_inspect,
            center_age_encrypt,center_age_decrypt
        ])
        .build(tauri::generate_context!())
        .expect("Admin Center could not start")
        .run(|app,event| {
            if matches!(event, tauri::RunEvent::Exit) {
                // Ordinary close has already drained the original owner.
                // Only nonblocking fallback cleanup belongs on this thread.
                cen03_native::release_original_owner_on_native_exit(app);
            }
        });
}

#[cfg(test)]
mod center_atlas_integration_tests {
    use super::*;
    #[test]
    fn unsigned_publisher_request_export_does_not_look_like_a_license() {
        let value=serde_json::json!({
            "schema":"IWXA_PUBLISHER_TEST_LICENSE_REQUEST/1",
            "kind":"TEST_LICENSE_REQUEST","requestId":"request:admin:001",
            "requestedAt":"2026-11-11T12:00:00.000Z","environment":"TEST",
            "subject":{"type":"ORGANIZATION","id":"org:example","name":"Test org"},
            "product":{"id":"IWXA_ADMIN_CENTER","version":"0.4.0"},
            "featureIds":["WORKSPACE"],"termDays":30,"seats":1,
            "status":"UNSIGNED_REQUEST"
        }).to_string();
        let folder=scratch();
        let path=folder.join("iwxa-test-license-request-test.json");
        center_unsigned_publisher_request_write(&path,&value).unwrap();
        assert_eq!(std::fs::read_to_string(&path).unwrap(),value);
        assert!(center_unsigned_publisher_request_write(&path,&value).is_err());
        assert!(center_unsigned_publisher_request_validate(
            &value.replace("\"UNSIGNED_REQUEST\"","\"ISSUED\"")).is_err());
        assert!(center_unsigned_publisher_request_validate(
            &value.replace("\"status\":\"UNSIGNED_REQUEST\"",
                "\"status\":\"UNSIGNED_REQUEST\",\"licenseId\":\"forged\"")).is_err());
        let _=std::fs::remove_dir_all(folder);
    }
    #[test]
    fn setup_core_selected_root_preserves_original_center_store_structure(){
        let base=std::env::temp_dir().join("iwxa-admin-selected-data");
        let own=base.join("atlas-store-v1");
        assert_eq!(center_age_root_under(&base),base.join("t3-age"));
        assert_eq!(center_atlas_root_under(&own,"org-a").unwrap(),
                   base.join("atlas-store-v1/organizations/org-a"));
        assert_eq!(own.join("preparation"),base.join("atlas-store-v1/preparation"));
    }
    #[test]
    fn age_identity_does_not_land_inside_atlas_project_store(){
        let base=std::env::temp_dir().join("iwxa-admin-center");
        let root=center_age_root_under(&base);
        assert_eq!(root,base.join("t3-age"));
        assert_ne!(root,base.join("atlas-store-v1").join("t3-age"));
    }
    fn scratch() -> PathBuf {
        let path = std::env::temp_dir().join(format!("center-atlas-test-{}", Uuid::new_v4()));
        fs::create_dir_all(&path).expect("create test dir");
        path
    }
    #[test]
    fn center_reads_real_atlas_desktop_store_without_owning_a_second_copy() {
        let base = scratch();
        let center_dir = base.join("ru.iwxa.admin-center");
        let public_root = center_public_atlas_root_under(&center_dir).unwrap();
        assert_eq!(public_root, base.join("ru.iwxa.atlas").join("atlas-store-v1"));
        assert!(center_public_atlas_root_under(&base.join("wrong-application")).is_err());
        assert!(center_public_atlas_open_root(&public_root).is_err());
        assert!(!public_root.exists(), "read-only open must not create missing Atlas root");
        let project = serde_json::json!({
            "id":"atlas-project-1", "items":[{"id":"atlas-work-1","title":"Work"}],
            "dependencies":[]
        });
        let first = serde_json::json!({
            "schema":"atlas.project/1", "revision":1, "projects":[project]
        });
        let written = commit_root(&public_root, "none", first.clone()).unwrap();
        let observed = center_public_atlas_open_root(&public_root).unwrap();
        assert_eq!(observed.generation, written.generation);
        assert_eq!(observed.snapshot, first);
        let revised = serde_json::json!({
            "schema":"atlas.project/1", "revision":2,
            "projects":[{"id":"atlas-project-1","items":[
                {"id":"atlas-work-1","title":"Work"},
                {"id":"atlas-work-2","title":"Added"}],"dependencies":[]}]
        });
        let next = commit_root(&public_root, &written.generation, revised.clone()).unwrap();
        let readback = center_public_atlas_open_root(&public_root).unwrap();
        assert_eq!(readback.snapshot, revised);
        assert_eq!(readback.generation, next.generation);
        assert_eq!(readback.snapshot["projects"][0]["items"][0]["id"], "atlas-work-1");
        assert!(!center_dir.join("atlas-store-v1").exists(),
            "public Atlas read must never initialize a Center project store");
        fs::remove_dir_all(base).unwrap();
    }
    #[test]
    fn native_atlas_scopes_are_separate_and_path_components_are_restricted() {
        let base = scratch();
        let a = center_atlas_root_under(&base, "org-a").unwrap();
        let b = center_atlas_root_under(&base, "org-b").unwrap();
        assert_ne!(a, b);
        for bad in ["", ".", "..", "../private", "other/org", "org\\\\secret", "a.b"] {
            assert!(center_atlas_root_under(&base, bad).is_err(), "{bad}");
        }
        let _ = fs::remove_dir_all(base);
    }
    #[test]
    fn real_atlas_native_commit_restart_and_cross_org_isolation() {
        let base = scratch();
        let first = center_atlas_root_under(&base, "org-a").unwrap();
        let second = center_atlas_root_under(&base, "org-b").unwrap();
        let snapshot = serde_json::json!({"schema":"atlas.project/1","revision":1,"projects":[]});
        let outcome = commit_root(&first, "none", snapshot.clone()).unwrap();
        assert_eq!(outcome.revision, 1);
        let read = center_atlas_open_root(&first).unwrap();
        assert_eq!(read.generation, outcome.generation);
        assert_eq!(read.snapshot, snapshot);
        assert_eq!(center_atlas_open_root(&second).unwrap().generation, "none");
        assert!(commit_root(&first, "none", snapshot).is_err());
        let _ = fs::remove_dir_all(base);
    }
 
    #[test]
    fn native_atlas_reopens_in_a_second_windows_process() {
        // This is an actual process boundary, not a second call to load_root
        // in the same process. The second execution uses the same filesystem.
        let base = scratch();
        let executable = std::env::current_exe().expect("current test executable");
        for phase in ["write", "read"] {
            let output = std::process::Command::new(&executable)
                .args(["--exact", "center_atlas_integration_tests::native_atlas_child_phase", "--nocapture"])
                .env("IWXA_CENTER_ATLAS_RELAUNCH_ROOT", &base)
                .env("IWXA_CENTER_ATLAS_RELAUNCH_PHASE", phase)
                .output()
                .expect("launch independent native Atlas phase");
            assert!(output.status.success(),
                "Native Atlas {phase} failed:\nstdout:\n{}\nstderr:\n{}",
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr));
        }
        assert!(base.join("generation.txt").exists());
        fs::remove_dir_all(base).expect("clean scratch root");
    }
    #[test]
    fn native_atlas_child_phase() {
        let root = match std::env::var_os("IWXA_CENTER_ATLAS_RELAUNCH_ROOT") {
            Some(path) => PathBuf::from(path),
            None => return,
        };
        let org_a = center_atlas_root_under(&root, "org-a").expect("org A");
        let org_b = center_atlas_root_under(&root, "org-b").expect("org B");
        match std::env::var("IWXA_CENTER_ATLAS_RELAUNCH_PHASE").as_deref() {
            Ok("write") => {
                let snapshot = serde_json::json!({
                    "schema":"atlas.project/1","revision":1,"projects":[]
                });
                let receipt = commit_root(&org_a, "none", snapshot).expect("first process write");
                fs::write(root.join("generation.txt"), receipt.generation)
                    .expect("write verified receipt");
                assert_eq!(center_atlas_open_root(&org_b).unwrap().generation, "none");
            }
            Ok("read") => {
                let original = fs::read_to_string(root.join("generation.txt"))
                    .expect("first process generation");
                let readback = center_atlas_open_root(&org_a).expect("second process readback");
                assert_eq!(readback.generation, original);
                assert_eq!(readback.snapshot["schema"], "atlas.project/1");
                assert_eq!(readback.snapshot["revision"], 1);
                assert_eq!(center_atlas_open_root(&org_b).unwrap().generation, "none");
                assert!(commit_root(&org_a, "none", readback.snapshot).is_err(),
                    "stale write cannot replace readback");
            }
            other => panic!("Unknown qualification phase: {other:?}"),
        }
    }

    #[test]
    fn native_received_iwxa_uses_same_opaque_transport_and_size_limit() {
        let dir = scratch();
        let file = dir.join("employee-result.iwxa");
        let original: Vec<u8> = vec![0x50, 0x4b, 0x03, 0x04, 0xff, 0x00, 0x78, 0x01];
        fs::write(&file, &original).unwrap();
        assert_eq!(center_iwxa_carrier_read(&file).unwrap(), original);
        fs::write(&file, []).unwrap();
        assert!(center_iwxa_carrier_read(&file).is_err());
        let over_limit = std::fs::File::create(&file).unwrap();
        over_limit.set_len((CENTER_IWXA_CARRIER_LIMIT + 1) as u64).unwrap();
        drop(over_limit);
        assert!(center_iwxa_carrier_read(&file).is_err());
        fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn native_signed_iwxa_export_is_opaque_and_bounded() {
        assert!(center_iwxa_carrier_validate(&[]).is_err());
        assert!(center_iwxa_carrier_validate(&vec![0_u8; CENTER_IWXA_CARRIER_LIMIT + 1]).is_err());
        center_iwxa_carrier_validate(&vec![0_u8; CENTER_DRAFT_LIMIT + 1])
            .expect("a 9 MiB original T3 carrier must not be rejected as a draft");
        let bytes: Vec<u8> = vec![0, 0xff, 0x41, 0, 0x42];
        center_iwxa_carrier_validate(&bytes).expect("opaque carrier accepted for file save");
        let dir = scratch();
        let path = dir.join("roundtrip.iwxa");
        center_iwxa_carrier_write(&path, &bytes).expect("write and verify opaque bytes");
        assert_eq!(center_iwxa_carrier_read(&path).unwrap(), bytes);
        assert!(center_iwxa_carrier_write(&path, &[]).is_err());
        assert_eq!(center_iwxa_carrier_read(&path).unwrap(), bytes);
        std::fs::remove_dir_all(dir).expect("clean scratch");
    }
    #[test]
    fn named_signed_carrier_export_uses_exact_revision_and_rejects_bad_destination() {
        let revision = "a".repeat(64);
        let file_name = center_iwxa_carrier_file_name(&revision).unwrap();
        assert_eq!(file_name, format!("task-{revision}.iwxa"));
        for invalid in ["", "0", "../outside", "AAAAAAAA", "g"] {
            assert!(center_iwxa_carrier_file_name(invalid).is_err());
        }
        assert!(center_iwxa_carrier_file_name(&"A".repeat(64)).is_err());
        let dir = scratch();
        let bytes = [0x50, 0x4b, 0, 0xff, 0x01];
        assert!(center_iwxa_carrier_write(&dir, &bytes).is_err());
        let path = dir.join(file_name);
        center_iwxa_carrier_write(&path, &bytes).unwrap();
        assert_eq!(center_iwxa_carrier_read(&path).unwrap(), bytes);
        std::fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn native_manual_draft_export_import_is_bounded_and_roundtrips_exactly() {
        let root = scratch();
        let exported = root.join("manager-export.json");
        let content = serde_json::json!({
            "format":"iwxa.admin-center.draft","version":1,
            "organizations":[{"id":"test-org","name":"Manager test","workspaces":[],
              "participants":[],"assignments":[]}],
            "activeOrganizationId":"test-org",
            "updatedAt":"2026-11-05T00:00:00.000Z"
        }).to_string();
        center_draft_export_file(&exported, &content).unwrap();
        assert_eq!(center_draft_import_file(&exported).unwrap(), content);
        assert!(center_draft_export_file(&exported, "{invalid").is_err());
        assert_eq!(center_draft_import_file(&exported).unwrap(), content,
            "invalid export must not overwrite previously exported work");
        fs::write(&exported, "{}").unwrap();
        assert!(center_draft_import_file(&exported).is_err());
        fs::write(&exported, []).unwrap();
        assert!(center_draft_import_file(&exported).is_err());
        let large = fs::File::create(&exported).unwrap();
        large.set_len((CENTER_DRAFT_LIMIT + 1) as u64).unwrap();
        drop(large);
        assert!(center_draft_import_file(&exported).is_err());
        assert!(center_draft_export_file(&root, &content).is_err());
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn manual_exports_preserve_existing_data_on_invalid_input_or_destination() {
        let dir=scratch();
        let json=dir.join("existing-draft.json");
        let original=serde_json::json!({
            "format":"iwxa.admin-center.draft","version":1,
            "organizations":[],"activeOrganizationId":null,
            "updatedAt":"2026-11-06T00:00:00.000Z"
        }).to_string();
        center_draft_export_file(&json,&original).unwrap();
        assert_eq!(center_draft_import_file(&json).unwrap(),original);
        assert!(center_draft_export_file(&json,"{bad").is_err());
        assert_eq!(center_draft_import_file(&json).unwrap(),original);
        let carrier=dir.join("existing-result.iwxa");
        let previous=b"previous opaque payload".to_vec();
        center_iwxa_carrier_write(&carrier,&previous).unwrap();
        assert!(center_iwxa_carrier_write(&carrier,&[]).is_err());
        assert_eq!(center_iwxa_carrier_read(&carrier).unwrap(),previous);
        // An existing directory cannot be replaced by a file; publication
        // failure must leave the directory in place, not create a partial file.
        let folder=dir.join("already-a-folder");
        fs::create_dir_all(&folder).unwrap();
        assert!(center_draft_export_file(&folder,&original).is_err());
        assert!(folder.is_dir());
        assert!(center_iwxa_carrier_write(&folder,&previous).is_err());
        assert!(folder.is_dir());
        let updated=b"new verified opaque package".to_vec();
        center_iwxa_carrier_write(&carrier,&updated).unwrap();
        assert_eq!(center_iwxa_carrier_read(&carrier).unwrap(),updated);
        fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn preparation_draft_survives_reopen_without_pretending_to_be_t3_grant() {
        let base = scratch();
        let path = base.join("preparation");
        let valid = serde_json::json!({
            "format": "iwxa.admin-center.draft", "version": 1,
            "organizations": [], "activeOrganizationId": null,
            "updatedAt": "2026-11-04T00:00:00.000Z"
        }).to_string();
        assert!(center_draft_read_root(&path).unwrap().is_none());
        center_draft_save_root(&path, &valid).unwrap();
        let reopened = center_draft_read_root(&path).unwrap().unwrap();
        assert_eq!(reopened, valid);
        assert!(center_draft_save_root(&path, "{\"format\":\"fake\"}").is_err());
        assert_eq!(center_draft_read_root(&path).unwrap().unwrap(), valid);
        assert!(center_draft_save_root(&path, &"x".repeat(CENTER_DRAFT_LIMIT + 1)).is_err());
        assert_eq!(center_draft_read_root(&path).unwrap().unwrap(), valid);
        let _ = fs::remove_dir_all(base);
    }

}

