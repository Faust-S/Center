"""Focused native desktop navigation witness. No DOM driver or account secrets."""
from __future__ import annotations
import argparse, importlib.util, json, os, re, time
from pathlib import Path
STAGES=["LAUNCH","CATALOG","SEARCH","GOOGLE","MCP","N8N","MODEL_ROUTE","FILES_CONNECT","FILES_READBACK","COLD_RESTART","COLD_READBACK"]
class UI:
    def __init__(self,agent):
        from pywinauto import Desktop, keyboard
        self.agent=agent; self.desktop=Desktop(backend="uia"); self.keyboard=keyboard
    def root(self):
        import win32gui,win32process
        handles=[]
        def visit(hwnd,_):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd)=="IWXA Personal" and win32process.GetWindowThreadProcessId(hwnd)[1]==self.agent.process.pid:
                handles.append(hwnd)
        win32gui.EnumWindows(visit,None)
        if len(handles)!=1:raise RuntimeError("GUI_WINDOW")
        return self.desktop.window(handle=handles[0]).wrapper_object()
    def find(self,names=(),*,aid=None,kind=None,prefix=False,enabled=False,seconds=45):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                matches=[]
                for node in self.root().descendants():
                    info=node.element_info
                    if aid:
                        if info.automation_id!=aid:continue
                    elif not any((info.name or "").startswith(x) if prefix else info.name==x for x in names):continue
                    if kind and info.control_type not in kind:continue
                    if enabled and not node.is_enabled():continue
                    if node.is_visible():matches.append(node)
                if len(matches)==1:return matches[0]
                if len(matches)>1:
                    on=[node for node in matches if not node.element_info.element.CurrentIsOffscreen]
                    if len(on)==1:return on[0]
            except Exception:pass
            time.sleep(.2)
        raise RuntimeError("UIA_CONTROL")
    def reveal(self,node):
        try:node.iface_scroll_item.ScrollIntoView()
        except Exception:pass
    def click(self,names=(),*,aid=None,prefix=False,kind=("Button",)):
        node=self.find(names,aid=aid,kind=kind,prefix=prefix,enabled=True)
        self.reveal(node)
        try:node.invoke()
        except Exception:
            try:node.click_input()
            except Exception:raise RuntimeError("UIA_ACTION")
        time.sleep(.25)
    def text(self,names,*,prefix=False,seconds=45):
        return self.find(names,prefix=prefix,seconds=seconds)
    def edit(self,value,names=(),*,aid=None):
        node=self.find(names,aid=aid,kind=("Edit",),enabled=True)
        self.reveal(node)
        try:
            node.set_focus()
            self.keyboard.send_keys("^a{BACKSPACE}")
            if value:self.keyboard.send_keys(value,with_spaces=True,pause=.015)
            self.keyboard.send_keys("{TAB}")
        except Exception:raise RuntimeError("UIA_ACTION")
        if value:
            try:
                node=self.find(names,aid=aid,kind=("Edit",),seconds=5)
                if node.get_value()!=value:raise RuntimeError("UIA_READBACK")
            except AttributeError:
                if node.iface_value.CurrentValue!=value:raise RuntimeError("UIA_READBACK")
    def programs(self):
        self.click(aid="iwxa-profile-menu-trigger")
        self.click(aid="iwxa-menu-programs")
        self.find(("Поиск программ и сервисов","Search programs and services"),kind=("Edit",))
    def tab(self,catalog):
        labels=("Каталог и установка","Catalog and setup") if catalog else ("Мои программы и сервисы","My programs and services")
        self.click(labels,prefix=True)
    def search(self,value):
        self.edit(value,("Поиск программ и сервисов","Search programs and services"))
    def open_service(self,name):
        for catalog in (True,False):
            self.tab(catalog);self.search(name)
            try:
                self.find((name,),kind=("Button",),prefix=True,enabled=True,seconds=5)
                self.click((name,),prefix=True)
                return
            except RuntimeError as exc:
                if str(exc)!="UIA_CONTROL":raise
        raise RuntimeError("UIA_CONTROL")
    def done(self):
        self.click(("Готово","Done"))
        self.find(("Поиск программ и сервисов","Search programs and services"),kind=("Edit",))

def main(root,sandbox,result):
    if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("GITHUB_REPOSITORY")!="Faust-S/Center" or os.environ.get("RUNNER_ENVIRONMENT")!="github-hosted":
        raise RuntimeError("DISPOSABLE_RUNNER_REQUIRED")
    if root!=sandbox/"application":raise RuntimeError("SANDBOX_SCOPE")
    spec=importlib.util.spec_from_file_location("installed_owner",Path(os.environ["IWXA_CAPABILITIES_OWNER_HELPER"]).resolve(strict=True))
    owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
    completed=[];stage=STAGES[0];failure=None;agent=None
    def mark(name):
        nonlocal stage
        stage=name
    def passed():completed.append(stage)
    try:
        agent=owner.InstalledAgent(root,sandbox);agent.launch()
        ui=UI(agent)
        area=agent.query("work_areas")["active_id"]
        if not isinstance(area,str) or not area:raise RuntimeError("CORE_READBACK")
        passed()
        mark("CATALOG");ui.programs();ui.tab(True)
        ui.click(("Можно подключить","Can connect"))
        ui.click(("Все","All"))
        passed()
        mark("SEARCH");ui.search("IWXAUnmatchedQATerm20261202")
        ui.text(("Нет подходящих позиций.","No matching items."),prefix=True)
        ui.search("");passed()
        mark("GOOGLE");ui.open_service("Google")
        ui.text(("Аккаунты Google","Google accounts"),prefix=True)
        ui.done();passed()
        mark("MCP");ui.open_service("MCP HTTP")
        ui.text(("Настройка сервиса","Configure service"))
        ui.done();passed()
        mark("N8N");ui.open_service("n8n")
        ui.text(("Входящие события n8n","n8n incoming events"))
        ui.done();passed()
        mark("MODEL_ROUTE");ui.open_service("OpenAI API")
        ui.click(("Открыть модели","Open models"))
        ui.text(("Подготовьте модель для работы.","Prepare a model for work."),prefix=True)
        ui.programs();passed()
        mark("FILES_CONNECT")
        folder=sandbox/"data"/"capabilities-qa-files"
        folder.mkdir()
        (folder/"IWXA-Capabilities-QA.txt").write_text("Synthetic native UI qualification",encoding="utf-8")
        ui.click(aid="iwxa-rail-4")
        ui.text(("Личные файлы","Personal files"))
        ui.click(("Подключить папку","Connect folder","Изменить папку","Change folder"))
        ui.click(aid="iwxa-personal-folder-manual")
        # Windows paths are entered with a native ValuePattern; keyboard input
        # is not used for path separators or arbitrary user content.
        field=ui.find(aid="iwxa-personal-folder-path",kind=("Edit",),enabled=True)
        ui.reveal(field);field.set_focus();field.iface_value.SetValue(str(folder))
        ui.find(aid="iwxa-personal-folder-consent",kind=("CheckBox",),enabled=True)
        ui.click(aid="iwxa-personal-folder-consent",kind=("CheckBox",))
        ui.click(aid="iwxa-personal-folder-connect")
        ui.text(("Личная папка подключена.","Personal folder connected."),prefix=True,seconds=75)
        ui.click(("Открыть файлы","Open files"))
        passed()
        mark("FILES_READBACK")
        binding=owner.verify_personal_files(agent,folder.resolve())
        ui.find(aid="iwxa-files-root-status",seconds=60)
        passed()
        mark("COLD_RESTART");agent.stop();agent.launch()
        if agent.query("work_areas")["active_id"]!=area:raise RuntimeError("CORE_READBACK")
        passed()
        mark("COLD_READBACK")
        if owner.verify_personal_files(agent,folder.resolve())!=binding:raise RuntimeError("CORE_READBACK")
        ui.click(aid="iwxa-rail-4");ui.find(aid="iwxa-files-root-status",seconds=60)
        ui.programs();ui.tab(True);ui.search("Google")
        ui.find(("Google",),kind=("Button",),prefix=True,enabled=True)
        passed()
    except Exception as exc:
        allowed={"UIA_CONTROL","UIA_ACTION","UIA_READBACK","GUI_WINDOW","GUI_TIMEOUT","CORE_READBACK","AGENT_NOT_READY","AGENT_STOP","FILES_READBACK"}
        failure=str(exc) if type(exc) is RuntimeError and str(exc) in allowed else "ASSERTION" if isinstance(exc,AssertionError) else "OTHER"
    finally:
        if agent is not None:
            try:agent.stop()
            except Exception:failure=failure or "AGENT_STOP"
        good=failure is None and completed==STAGES
        result.write_text(json.dumps({"status":"PASS" if good else "FAIL","stages":completed,"stage":stage,"failure":failure,"input":"NATIVE_WINDOWS_UI_AUTOMATION"},ensure_ascii=True),encoding="utf-8")
    return 0 if good else 1
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for flag in ("program-root","sandbox-root","result-path"):
        parser.add_argument("--"+flag,type=Path,required=True)
    args=parser.parse_args()
    raise SystemExit(main(args.program_root.resolve(strict=True),args.sandbox_root.resolve(strict=True),args.result_path.resolve()))
