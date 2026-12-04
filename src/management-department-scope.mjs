// Department plan is a presentation aid, never an authority or signed membership.
/** @typedef {{id:string,name:string,workspacePlanned:boolean,participantIds:string[]}} Unit */
/** @typedef {{participantId:string,name:string,status:string,link:{personId:string,enrollmentId:string}|null}} Contact */
/** @typedef {{id:string,participantId:string,title:string,scope:{kind:string,ids:string[]},requestedActions:string[]}} Appointment */
/** @typedef {{workspaceId:string,units:Unit[],contacts:Contact[],employees:{personId:string,participantId:string|null}[]}} Identity */
/** @param {Identity|null} identity @param {{appointments:Appointment[]}|undefined} plan */
export function projectDepartmentAppointments(identity,plan){
 if(!identity||!plan)return [];
 const units=new Map(identity.units.map(u=>[u.id,u]));
 const contacts=new Map(identity.contacts.map(c=>[c.participantId,c]));
 return plan.appointments.filter(a=>a.scope.kind==='DEPARTMENT').map(a=>{
   const selected=a.scope.ids.map(id=>units.get(id)).filter(Boolean);
   const current=selected.filter(u=>u.workspacePlanned);
   const members=new Set(current.flatMap(u=>u.participantIds));
   const contact=contacts.get(a.participantId);
   const linked=contact?.status==='ON_READ_PAGE'?contact.link:null;
   const plannedPeople=identity.employees.filter(e=>e.participantId!==null&&members.has(e.participantId)&&e.personId!==linked?.personId);
   const overlapping=identity.units.filter(u=>u.workspacePlanned&&!a.scope.ids.includes(u.id));
   return {appointmentId:a.id,participantId:a.participantId,name:contact?.name??a.participantId,title:a.title,
     unitIds:[...a.scope.ids],unitNames:selected.map(u=>u.name),workspacePlanned:current.length>0,
     personId:linked?.personId??null,enrollmentId:linked?.enrollmentId??null,
     requestedActions:[...a.requestedActions],plannedPersonIds:plannedPeople.map(e=>e.personId),
     otherUnitNames:overlapping.map(u=>u.name),unmatchedMembers:[...members].filter(id=>contacts.get(id)?.status!=='ON_READ_PAGE').length,
     outsideOrUnlinkedOnPage:identity.employees.filter(e=>e.personId!==linked?.personId&&!plannedPeople.some(p=>p.personId===e.personId)).length};
 });
}
/** @param {ReturnType<typeof projectDepartmentAppointments>} appointments @param {{employeePersonId:string,enrollmentId:string}|null} grant */
export function departmentAppointmentsForGrant(appointments,grant){
 return grant?appointments.filter(a=>a.personId===grant.employeePersonId&&a.enrollmentId===grant.enrollmentId):[];
}
