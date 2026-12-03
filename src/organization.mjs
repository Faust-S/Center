import {validateManagementIdentityLinks,applyManagementIdentityLink} from './management-identity-links.mjs';
// Product preparation model. It cannot issue grants, sign transfers or accept results.
export const DRAFT_FORMAT = 'iwxa.admin-center.draft';
const clone = value => structuredClone(value);
const fail = code => { throw Object.assign(new Error(code), {code}); };
const requireValue = (ok, code) => { if (!ok) fail(code); };
const text = (value, code, max = 4000) => {
  requireValue(typeof value === 'string' && value.trim().length > 0 && value.length <= max, code);
  return value.trim();
};
const byId = (rows, id, code) => rows.find(row => row.id === id) ?? fail(code);
const unique = rows => new Set(rows.map(row => row.id)).size === rows.length;
const iso = value => typeof value === 'string' && Number.isFinite(Date.parse(value));
const day = value => value === '' || (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value);

/* Organization design in the existing preparation draft. No grant, signer,
   identity, authorization decision or separate persistence lives here. */
export const MANAGEMENT_ACTIONS=Object.freeze({
  observe:'Просмотр деятельности',
  issue:'Выдача поручений',
  review:'Приёмка результатов',
  apply:'Применение результатов',
  projects:'Координация проектов Atlas',
  people:'Подключение сотрудников',
  seats:'Распределение лицензий',
  access:'Настройка полномочий'
});
export const MANAGEMENT_ROLES=Object.freeze({
  DIRECTOR:'Директор',ADMINISTRATOR:'Администратор',DEPUTY:'Заместитель',
  DEPARTMENT_HEAD:'Начальник подразделения',CUSTOM:'Другая роль'
});
const defaultManagementActions=Object.freeze({
  DIRECTOR:Object.keys(MANAGEMENT_ACTIONS),
  ADMINISTRATOR:['observe','people','seats','access'],
  DEPUTY:['observe','issue','review','projects'],
  DEPARTMENT_HEAD:['observe','issue','review','projects'],
  CUSTOM:[]
});
/** A proposal template, NEVER an effective permission. @param {string} role */
export function managementRoleTemplate(role){
  requireValue(typeof role==='string'&&Object.hasOwn(MANAGEMENT_ROLES,role),'MANAGEMENT_ROLE_INVALID');
  return [...defaultManagementActions[role]];
}
const managementEmpty=()=>({units:[],appointments:[]});
const exactKeys=(row,keys)=>row&&typeof row==='object'&&!Array.isArray(row)&&
  Object.keys(row).length===keys.length&&keys.every(k=>Object.hasOwn(row,k));
const validList=(rows,max=2000)=>Array.isArray(rows)&&rows.length<=max&&
  rows.every(row=>typeof row==='string'&&row.length>0&&row.length<=160)&&
  new Set(rows).size===rows.length;
function validateManagementPlan(org){
  if(org.managementPlan===undefined)return;
  const plan=org.managementPlan;
  requireValue(exactKeys(plan,['units','appointments'])&&Array.isArray(plan.units)&&
    Array.isArray(plan.appointments)&&plan.units.length<=2000&&plan.appointments.length<=2000,
    'MANAGEMENT_PLAN_INVALID');
  for(const unit of plan.units){
    requireValue(exactKeys(unit,['id','name','parentId','participantIds','workspaceIds']),
      'MANAGEMENT_UNIT_INVALID');
    text(unit.id,'MANAGEMENT_UNIT_INVALID',160);text(unit.name,'MANAGEMENT_UNIT_INVALID',160);
    requireValue(unit.parentId===null||typeof unit.parentId==='string','MANAGEMENT_UNIT_INVALID');
    requireValue(validList(unit.participantIds)&&validList(unit.workspaceIds),'MANAGEMENT_UNIT_INVALID');
    for(const person of unit.participantIds)byId(org.participants,person,'PARTICIPANT_NOT_FOUND');
    for(const workspace of unit.workspaceIds)byId(org.workspaces,workspace,'WORKSPACE_NOT_FOUND');
  }
  requireValue(unique(plan.units),'MANAGEMENT_UNIT_INVALID');
  const units=new Map(plan.units.map(unit=>[unit.id,unit]));
  for(const unit of plan.units){
    const seen=new Set([unit.id]);let parent=unit.parentId;
    while(parent!==null){
      requireValue(units.has(parent),'MANAGEMENT_UNIT_NOT_FOUND');
      requireValue(!seen.has(parent),'MANAGEMENT_UNIT_CYCLE');
      seen.add(parent);parent=units.get(parent).parentId;
    }
  }
  for(const ap of plan.appointments){
    requireValue(exactKeys(ap,['id','participantId','role','title','scope','requestedActions']),
      'MANAGEMENT_APPOINTMENT_INVALID');
    text(ap.id,'MANAGEMENT_APPOINTMENT_INVALID',160);
    byId(org.participants,ap.participantId,'PARTICIPANT_NOT_FOUND');
    requireValue(typeof ap.role==='string'&&Object.hasOwn(MANAGEMENT_ROLES,ap.role),'MANAGEMENT_ROLE_INVALID');
    text(ap.title,'MANAGEMENT_APPOINTMENT_INVALID',160);
    requireValue(exactKeys(ap.scope,['kind','ids'])&&
      ['ORGANIZATION','DEPARTMENT','WORKSPACE'].includes(ap.scope.kind)&&validList(ap.scope.ids),
      'MANAGEMENT_SCOPE_INVALID');
    requireValue(ap.scope.kind==='ORGANIZATION'?ap.scope.ids.length===0:ap.scope.ids.length>0,
      'MANAGEMENT_SCOPE_INVALID');
    if(ap.scope.kind==='DEPARTMENT')for(const unit of ap.scope.ids)
      requireValue(units.has(unit),'MANAGEMENT_UNIT_NOT_FOUND');
    if(ap.scope.kind==='WORKSPACE')for(const workspace of ap.scope.ids)
      byId(org.workspaces,workspace,'WORKSPACE_NOT_FOUND');
    requireValue(validList(ap.requestedActions,Object.keys(MANAGEMENT_ACTIONS).length)&&
      ap.requestedActions.every(a=>Object.hasOwn(MANAGEMENT_ACTIONS,a)),'MANAGEMENT_ACTION_INVALID');
  }
  requireValue(unique(plan.appointments),'MANAGEMENT_APPOINTMENT_INVALID');
}
function updateManagementPlan(org,command,id){
  const plan=org.managementPlan??managementEmpty();
  if(command.type==='SAVE_MANAGEMENT_UNIT'){
    const old=command.unitId?byId(plan.units,command.unitId,'MANAGEMENT_UNIT_NOT_FOUND'):null;
    const unit={id:old?.id??id(),name:text(command.name,'MANAGEMENT_UNIT_INVALID',160),
      parentId:command.parentId??null,participantIds:clone(command.participantIds),
      workspaceIds:clone(command.workspaceIds)};
    if(old)plan.units[plan.units.indexOf(old)]=unit;else plan.units.push(unit);
  }else if(command.type==='REMOVE_MANAGEMENT_UNIT'){
    byId(plan.units,command.unitId,'MANAGEMENT_UNIT_NOT_FOUND');
    requireValue(!plan.units.some(u=>u.parentId===command.unitId)&&
      !plan.appointments.some(a=>a.scope.kind==='DEPARTMENT'&&a.scope.ids.includes(command.unitId)),
      'MANAGEMENT_UNIT_IN_USE');
    plan.units=plan.units.filter(u=>u.id!==command.unitId);
  }else if(command.type==='SAVE_MANAGEMENT_APPOINTMENT'){
    const old=command.appointmentId?byId(plan.appointments,command.appointmentId,'MANAGEMENT_APPOINTMENT_NOT_FOUND'):null;
    const ap={id:old?.id??id(),participantId:command.participantId,role:command.role,
      title:text(command.title,'MANAGEMENT_APPOINTMENT_INVALID',160),
      scope:clone(command.scope),requestedActions:clone(command.requestedActions)};
    if(old)plan.appointments[plan.appointments.indexOf(old)]=ap;else plan.appointments.push(ap);
  }else if(command.type==='REMOVE_MANAGEMENT_APPOINTMENT'){
    byId(plan.appointments,command.appointmentId,'MANAGEMENT_APPOINTMENT_NOT_FOUND');
    plan.appointments=plan.appointments.filter(a=>a.id!==command.appointmentId);
  }else fail('COMMAND_UNKNOWN');
  org.managementPlan=plan;
  validateManagementPlan(org);
}

/** Direct organizational associations from the existing management plan. No grant inference.
 * @param {any} org @param {string} unitId */
export function managementUnitView(org,unitId){
  const units=org?.managementPlan?.units??[];
  const unit=units.find(u=>u.id===unitId);
  if(!unit)return null;
  const path=[unit.name],seen=new Set([unit.id]);
  let parentId=unit.parentId;
  while(parentId!==null){
    const parent=units.find(u=>u.id===parentId);
    if(!parent||seen.has(parentId))return null;
    seen.add(parentId);path.unshift(parent.name);parentId=parent.parentId;
  }
  const participantIds=new Set(unit.participantIds),workspaceIds=new Set(unit.workspaceIds);
  return {unit,path:path.join(' / '),
    participants:(org.participants??[]).filter(p=>participantIds.has(p.id)),
    workspaces:(org.workspaces??[]).filter(w=>workspaceIds.has(w.id)),
    assignments:(org.assignments??[]).filter(a=>workspaceIds.has(a.workspaceId)),
    appointments:(org.managementPlan?.appointments??[]).filter(a=>
      a.scope.kind==='DEPARTMENT'&&a.scope.ids.includes(unitId))};
}

export function emptyDraft(now = new Date().toISOString()) {
  return {format: DRAFT_FORMAT, version: 1, organizations: [], activeOrganizationId: null, updatedAt: now};
}

export function validateDraft(state) {
  requireValue(state && state.format === DRAFT_FORMAT && state.version === 1, 'DRAFT_FORMAT_INVALID');
  requireValue(Array.isArray(state.organizations) && state.organizations.length <= 100 && unique(state.organizations), 'ORGANIZATIONS_INVALID');
  requireValue(iso(state.updatedAt), 'DRAFT_DATE_INVALID');
  for (const org of state.organizations) {
    text(org.id, 'ORGANIZATION_ID_INVALID', 160); text(org.name, 'ORGANIZATION_NAME_REQUIRED', 160);
    requireValue(['GROUP', 'ORGANIZATION'].includes(org.kind), 'ORGANIZATION_KIND_INVALID');
    for (const key of ['workspaces', 'participants', 'assignments']) {
      requireValue(Array.isArray(org[key]) && org[key].length <= 2000 && unique(org[key]), 'COLLECTION_INVALID');
    }
    for (const workspace of org.workspaces) {
      text(workspace.id, 'WORKSPACE_ID_INVALID', 160); text(workspace.name, 'WORKSPACE_NAME_REQUIRED', 160);
      if (workspace.atlasRef !== undefined && workspace.atlasRef !== null) validateAtlasRef(workspace.atlasRef);
    }
    for (const person of org.participants) {
      text(person.id, 'PARTICIPANT_ID_INVALID', 160); text(person.name, 'PARTICIPANT_NAME_REQUIRED', 160);
      requireValue(typeof person.roleLabel === 'string' && person.roleLabel.length <= 160, 'ROLE_LABEL_INVALID');
      requireValue(person.credentialState === 'NOT_ENROLLED', 'DRAFT_CREDENTIAL_CLAIM_DENIED');
      // Planning a Personal Agent seat does not issue a Publisher license or an organization grant.
      requireValue(person.personalAgentPlan === undefined || ['NONE', 'PLANNED'].includes(person.personalAgentPlan), 'AGENT_SEAT_PLAN_INVALID');
    }
    // Optional planning associations belong to this organization's existing
    // draft. They neither represent signed identities nor grant permissions.
    const bindings=org.atlasResourceBindings??[];
    requireValue(Array.isArray(bindings)&&bindings.length<=2000,'ATLAS_RESOURCE_BINDINGS_INVALID');
    requireValue(new Set(bindings.map(row=>row?.resourceId)).size===bindings.length,'ATLAS_RESOURCE_BINDINGS_INVALID');
    for(const binding of bindings){
      requireValue(binding&&typeof binding==='object'&&!Array.isArray(binding)&&
        Object.keys(binding).length===2,'ATLAS_RESOURCE_BINDINGS_INVALID');
      text(binding.resourceId,'ATLAS_RESOURCE_INVALID',160);
      byId(org.participants,binding.participantId,'PARTICIPANT_NOT_FOUND');
    }
    for (const assignment of org.assignments) validateAssignment(org, assignment);
    validateManagementPlan(org);
    validateManagementIdentityLinks(org);
  }
  requireValue(state.activeOrganizationId === null || state.organizations.some(org => org.id === state.activeOrganizationId), 'ACTIVE_ORGANIZATION_INVALID');
  return state;
}

function validateAtlasRef(value) {
  requireValue(value && typeof value === 'object' && !Array.isArray(value), 'ATLAS_REFERENCE_INVALID');
  const keys = Object.keys(value);
  requireValue((keys.length === 2 || (keys.length === 3 && Object.hasOwn(value, 'workId'))) &&
    keys.every(key => ['projectId', 'revision', 'workId'].includes(key)), 'ATLAS_REFERENCE_INVALID');
  text(value.projectId, 'ATLAS_REFERENCE_INVALID', 160);
  text(value.revision, 'ATLAS_REFERENCE_INVALID', 160);
  if (Object.hasOwn(value, 'workId')) text(value.workId, 'ATLAS_REFERENCE_INVALID', 160);
  // A draft link is never evidence that Atlas has verified this project or revision.
}

// The original effect key binds the whole applied set. Legacy single-result
// drafts omit this local recovery pointer. Neither shape confers authority.
/** @param {{resultRevisionId:string,applicationRevisionIds?:ReadonlyArray<string>}|null|undefined} ref */
export function appliedResultRevisionIds(ref){
  const sha=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
  if(!ref||!sha(ref.resultRevisionId))return null;
  if(!Object.hasOwn(ref,'applicationRevisionIds'))return [ref.resultRevisionId];
  const ids=ref.applicationRevisionIds;
  if(!Array.isArray(ids)||ids.length<2||ids.length>32||
     ![...ids].every(sha)||new Set(ids).size!==ids.length||
     !ids.includes(ref.resultRevisionId))return null;
  return [...ids].sort();
}

// Pointer to the original applied Result, not a grant or a second result store.
function validateSourceResultRef(org,assignment,ref){
  requireValue(ref&&typeof ref==='object'&&!Array.isArray(ref)&&
    (Object.keys(ref).length===6||Object.keys(ref).length===7)&&Object.keys(ref).every(k=>
      ['organizationId','workspaceId','taskId','taskRevisionId','resultRevisionId','acceptanceId','applicationRevisionIds'].includes(k))&&
    appliedResultRevisionIds(ref)!==null&&
    (!Object.hasOwn(ref,'applicationRevisionIds')||/^[a-f0-9]{64}$/.test(ref.acceptanceId)),
    'DRAFT_SOURCE_RESULT_REFERENCE_INVALID');
  requireValue(ref.organizationId===org.id&&ref.workspaceId===assignment.workspaceId,
    'DRAFT_SOURCE_RESULT_SCOPE_CHANGED');
  requireValue(typeof ref.taskId==='string'&&ref.taskId.startsWith('task:')&&
    typeof ref.taskRevisionId==='string'&&/^[a-f0-9]{64}$/.test(ref.taskRevisionId)&&
    typeof ref.resultRevisionId==='string'&&/^[a-f0-9]{64}$/.test(ref.resultRevisionId)&&
    typeof ref.acceptanceId==='string'&&ref.acceptanceId.length>0&&ref.acceptanceId.length<=160,
    'DRAFT_SOURCE_RESULT_REFERENCE_INVALID');
}
function validateAssignment(org, assignment) {
  text(assignment.id, 'ASSIGNMENT_ID_INVALID', 160); text(assignment.title, 'ASSIGNMENT_TITLE_REQUIRED', 200);
  requireValue(assignment.status === 'DRAFT', 'DRAFT_AUTHORITY_CLAIM_DENIED');
  byId(org.workspaces, assignment.workspaceId, 'WORKSPACE_NOT_FOUND');
  if (assignment.assigneeId) byId(org.participants, assignment.assigneeId, 'ASSIGNEE_NOT_FOUND');
  if (assignment.reviewerId) byId(org.participants, assignment.reviewerId, 'REVIEWER_NOT_FOUND');
  requireValue(typeof assignment.description === 'string' && assignment.description.length <= 6000, 'DESCRIPTION_INVALID');
  requireValue(typeof assignment.criteria === 'string' && assignment.criteria.length <= 2000, 'CRITERIA_INVALID');
  requireValue(day(assignment.dueDate), 'DUE_DATE_INVALID');
  requireValue(['normal', 'high'].includes(assignment.priority), 'PRIORITY_INVALID');
  requireValue(Number.isSafeInteger(assignment.editNumber) && assignment.editNumber > 0, 'EDIT_NUMBER_INVALID');
  requireValue(iso(assignment.createdAt) && iso(assignment.updatedAt), 'ASSIGNMENT_DATE_INVALID');
  if (assignment.atlasRef !== null) validateAtlasRef(assignment.atlasRef);
  if (assignment.sourceResultRef != null) validateSourceResultRef(org,assignment,assignment.sourceResultRef);
}

export function applyDraftCommand(current, command, {id = () => crypto.randomUUID(), now = () => new Date().toISOString()} = {}) {
  validateDraft(current);
  requireValue(command && typeof command.type === 'string', 'COMMAND_REQUIRED');
  const state = clone(current), at = now();
  if (command.type === 'CREATE_ORGANIZATION') {
    const org = {id: id(), name: text(command.name, 'ORGANIZATION_NAME_REQUIRED', 160), kind: command.kind ?? 'GROUP', workspaces: [], participants: [], assignments: []};
    state.organizations.push(org); state.activeOrganizationId = org.id;
  } else if (command.type === 'SELECT_ORGANIZATION') {
    state.activeOrganizationId = byId(state.organizations, command.organizationId, 'ORGANIZATION_NOT_FOUND').id;
  } else {
    const org = byId(state.organizations, command.organizationId, 'ORGANIZATION_NOT_FOUND');
    requireValue(state.activeOrganizationId === org.id, 'ORGANIZATION_CONTEXT_CHANGED');
    if (command.type === 'ADD_WORKSPACE') {
      org.workspaces.push({id: id(), name: text(command.name, 'WORKSPACE_NAME_REQUIRED', 160), atlasRef: null});
    } else if (command.type === 'ADD_PARTICIPANT') {
      org.participants.push({id: id(), name: text(command.name, 'PARTICIPANT_NAME_REQUIRED', 160), roleLabel: command.roleLabel?.trim() ?? '', credentialState: 'NOT_ENROLLED', personalAgentPlan: 'NONE'});
    } else if (command.type === 'PLAN_PERSONAL_AGENT_ACCESS') {
      const person = byId(org.participants, command.participantId, 'PARTICIPANT_NOT_FOUND');
      requireValue(['NONE', 'PLANNED'].includes(command.plan), 'AGENT_SEAT_PLAN_INVALID');
      person.personalAgentPlan = command.plan;
    } else if (command.type === 'LINK_ATLAS_WORKSPACE') {
      const workspace = byId(org.workspaces, command.workspaceId, 'WORKSPACE_NOT_FOUND');
      const ref = command.atlasRef;
      if (ref !== null) validateAtlasRef(ref);
      workspace.atlasRef = ref;
    } else if (command.type === 'LINK_ATLAS_RESOURCE_PARTICIPANT') {
      const resourceId=text(command.resourceId,'ATLAS_RESOURCE_INVALID',160);
      if(command.participantId!==null)
        byId(org.participants,command.participantId,'PARTICIPANT_NOT_FOUND');
      const next=(org.atlasResourceBindings??[]).filter(row=>row.resourceId!==resourceId);
      if(command.participantId!==null)next.push({resourceId,participantId:command.participantId});
      org.atlasResourceBindings=next;
    } else if (['LINK_MANAGEMENT_IDENTITY','UNLINK_MANAGEMENT_IDENTITY'].includes(command.type)) {
      applyManagementIdentityLink(org,command);
    } else if (['SAVE_MANAGEMENT_UNIT','REMOVE_MANAGEMENT_UNIT','SAVE_MANAGEMENT_APPOINTMENT','REMOVE_MANAGEMENT_APPOINTMENT'].includes(command.type)) {
      updateManagementPlan(org,command,id);
    } else if (command.type === 'SAVE_ASSIGNMENT') {
      const old = command.assignmentId ? byId(org.assignments, command.assignmentId, 'ASSIGNMENT_NOT_FOUND') : null;
      if (old) requireValue(old.editNumber === command.expectedEditNumber, 'DRAFT_EDIT_CONFLICT');
      const record = {id: old?.id ?? id(), title: text(command.title, 'ASSIGNMENT_TITLE_REQUIRED', 200), workspaceId: command.workspaceId,
        assigneeId: command.assigneeId || null, reviewerId: command.reviewerId || null,
        description: command.description ?? '', criteria: command.criteria ?? '', dueDate: command.dueDate ?? '', priority: command.priority ?? 'normal',
        atlasRef: Object.hasOwn(command, 'atlasRef') ? command.atlasRef : (old?.atlasRef ?? null),
        sourceResultRef: Object.hasOwn(command, 'sourceResultRef') ? command.sourceResultRef : (old?.sourceResultRef ?? null),
        status: 'DRAFT', editNumber: (old?.editNumber ?? 0) + 1,
        createdAt: old?.createdAt ?? at, updatedAt: at};
      validateAssignment(org, record);
      if (old) org.assignments[org.assignments.findIndex(row => row.id === old.id)] = record;
      else org.assignments.push(record);
    } else fail('COMMAND_UNKNOWN');
  }
  state.updatedAt = at;
  return validateDraft(state);
}

export function encodeDraft(state) {
  validateDraft(state);
  return JSON.stringify(state, null, 2) + '\n';
}
export function decodeDraft(raw) {
  requireValue(typeof raw === 'string' && raw.length <= 8 * 1024 * 1024, 'DRAFT_SIZE_INVALID');
  let parsed;
  try { parsed = JSON.parse(raw); } catch { fail('DRAFT_JSON_INVALID'); }
  return clone(validateDraft(parsed));
}
export function overview(state, today = new Date().toISOString().slice(0, 10)) {
  const org = state.organizations.find(row => row.id === state.activeOrganizationId);
  return {workspaces: org?.workspaces.length ?? 0, participants: org?.participants.length ?? 0,
    drafts: org?.assignments.length ?? 0, overdueDrafts: org?.assignments.filter(row => row.dueDate && row.dueDate < today).length ?? 0,
    issued: null, accepted: null};
}

export function assignmentText(org, assignment) {
  validateAssignment(org, assignment);
  requireValue(assignment.criteria.trim() && assignment.assigneeId && assignment.reviewerId, 'ASSIGNMENT_NOT_READY');
  const assignee = byId(org.participants, assignment.assigneeId, 'ASSIGNEE_NOT_FOUND');
  const reviewer = byId(org.participants, assignment.reviewerId, 'REVIEWER_NOT_FOUND');
  const atlas = assignment.atlasRef ? `\nAtlas project: ${assignment.atlasRef.projectId} @ ${assignment.atlasRef.revision}${assignment.atlasRef.workId ? `\nAtlas work: ${assignment.atlasRef.workId}` : ''}` : '';
  const source=assignment.sourceResultRef;
  const prior=source ? `\nPreviously applied Result reference:\nTask: ${source.taskId}\nTask revision: ${source.taskRevisionId}\nResult revision: ${source.resultRevisionId}\nAcceptance: ${source.acceptanceId}` : '';
  const value = `${assignment.title}\n\n${assignment.description}\n\nAcceptance criteria:\n${assignment.criteria}\n\nAssignee: ${assignee.name}\nReviewer: ${reviewer.name}\nDue: ${assignment.dueDate || 'Not specified'}${atlas}${prior}`;
  requireValue(value.length <= 10000, 'ASSIGNMENT_TEXT_TOO_LARGE');
  return value;
}
