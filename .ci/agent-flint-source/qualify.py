"""Exact source-only Flint qualification. No private source/logs published."""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent065-modeling"))
from qualify import Qualification,cleanup_private,status
P="{\"agent\":\"6f254740a59823f4d55695d33103dcf52c21912d\",\"agentTree\":\"c67fda71b23a4d6ed60b69f4ab433c054cbc16d7\",\"scope\":\"AGENT0611_ORIGINAL_FLINT_DIAGNOSTIC\",\"installed_accepted\":false}"

def git(*args):
    return subprocess.check_output(["git",*args],stderr=subprocess.DEVNULL).decode().strip()

REQUEST=".github/ci-requests/agent-flint-source.json"
PREFIX="refs/heads/ci/once/agent-flint-source/"
P=json.loads(P)

def admit():
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    ref=os.environ["GITHUB_REF"]; head=git("rev-parse","HEAD")
    if os.environ["GITHUB_REPOSITORY"]!="Faust-S/Center" or os.environ["GITHUB_EVENT_NAME"]!="push" or not ref.startswith(PREFIX):
        return False
    parent=ref[len(PREFIX):]
    return (bool(re.fullmatch("[0-9a-f]{40}",parent)) and all(event.get(k) is False for k in ("created","deleted","forced"))
        and event.get("ref")==ref and event.get("before")==parent and event.get("after")==head==os.environ["GITHUB_SHA"]
        and git("rev-list","--parents","-n","1",head).split()==[head,parent]
        and git("diff-tree","--no-commit-id","--name-status","-r",parent,head)=="A\t"+REQUEST
        and json.loads(Path(REQUEST).read_text(encoding="utf-8"))=={**P,"prepared_sha":parent})

def run(q,token):
    if not q.checkout(token,P["agent"],P["agentTree"]):return False
    py=q.venv("flintqa",["requirements-ci.txt"])
    if py is None:return False
    code,out=q.run("ORIGINAL_FLINT_DIAGNOSTIC",[str(py),"-c","\nimport runpy,sys\nfrom runtime import flint_chart_supply as supply\nfrom runtime import flint_chart_request as request\nfrom runtime import flint_chart_output as output\nfrom runtime import flint_chart_proposal as proposal\nimport json\nSAFE={'professional_flint_lock_changed','professional_flint_server_changed','professional_flint_catalog_changed',\n      'flint_chart_validation_failed','flint_chart_validation_result_invalid','flint_chart_render_failed',\n      'flint_chart_validation_not_passed','flint_chart_render_missing','flint_chart_render_content_invalid',\n      'flint_chart_png_size_invalid','flint_chart_png_encoding_invalid','flint_chart_png_dimensions_invalid',\n      'flint_chart_png_decode_failed','flint_chart_output_invalid','flint_chart_output_specification_changed',\n      'flint_chart_output_image_changed','flint_chart_specification_invalid','flint_chart_author_description_invalid'}\nstage='START';case='NONE'\ndef marker(value):\n    print('DIAG_STAGE='+value,flush=True)\ndef wrap(fn,name):\n    def inner(*a,**kw):\n        global stage,case\n        stage=name\n        if name=='PROPOSAL':\n            value=json.loads(a[0]);kind=value.get('chart_type')\n            case={'Grouped Bar Chart':'GROUPED','Line Chart':'LINE','Scatter Plot':'SCATTER','Heatmap':'HEATMAP'}.get(kind,'OTHER')\n            print('DIAG_CASE='+case,flush=True)\n        marker(name)\n        if name=='RENDER':\n            caller,rows,authored=a[:3]\n            def call(tool,args):\n                global stage\n                stage={'validate_chart':'VALIDATE_RPC','render_chart':'RENDER_RPC'}.get(tool,'OTHER_RPC')\n                marker(stage)\n                reply=caller(tool,args)\n                print('DIAG_RPC_ERROR='+('YES' if reply.get('isError') else 'NO'),flush=True)\n                if tool=='validate_chart':\n                    report=reply.get('structuredContent')\n                    print('DIAG_VALID='+('YES' if isinstance(report,dict) and report.get('valid') is True else 'NO'),flush=True)\n                if tool=='render_chart':\n                    contents=reply.get('content')\n                    print('DIAG_CONTENT='+('SINGLE_IMAGE' if isinstance(contents,list) and len(contents)==1 and contents[0].get('type')=='image' else 'OTHER'),flush=True)\n                return reply\n            a=(call,rows,authored,*a[3:])\n        result=fn(*a,**kw)\n        marker(name+'_PASS')\n        return result\n    return inner\nsupply.negotiate=wrap(supply.negotiate,'NEGOTIATE')\nproposal.parse_model_chart=wrap(proposal.parse_model_chart,'PROPOSAL')\nrequest.render_chart=wrap(request.render_chart,'RENDER')\noutput.build_output=wrap(output.build_output,'OUTPUT')\noutput.verify_output=wrap(output.verify_output,'VERIFY')\ntry:\n    runpy.run_path('tools/qualify_flint_original.py',run_name='__main__')\nexcept Exception as exc:\n    print('DIAG_REASON='+ (str(exc) if str(exc) in SAFE else type(exc).__name__ if type(exc).__name__ in ('ValueError','RuntimeError','TypeError','KeyError','CalledProcessError','StdioTransportError','TimeoutError') else 'OTHER'),flush=True)\n    sys.exit(1)\n"],cwd=q.src,timeout=300)
    allowed={
        "DIAG_STAGE":["START","NEGOTIATE","NEGOTIATE_PASS","PROPOSAL","PROPOSAL_PASS","RENDER","VALIDATE_RPC","RENDER_RPC","OTHER_RPC","RENDER_PASS","OUTPUT","OUTPUT_PASS","VERIFY","VERIFY_PASS"],
        "DIAG_CASE":["GROUPED","LINE","SCATTER","HEATMAP","OTHER"],
        "DIAG_VALID":["YES","NO"],"DIAG_RPC_ERROR":["YES","NO"],"DIAG_CONTENT":["SINGLE_IMAGE","OTHER"],
        "DIAG_REASON":["professional_flint_lock_changed","professional_flint_server_changed","professional_flint_catalog_changed","flint_chart_validation_failed","flint_chart_validation_result_invalid","flint_chart_render_failed","flint_chart_validation_not_passed","flint_chart_render_missing","flint_chart_render_content_invalid","flint_chart_png_size_invalid","flint_chart_png_encoding_invalid","flint_chart_png_dimensions_invalid","flint_chart_png_decode_failed","flint_chart_output_invalid","flint_chart_output_specification_changed","flint_chart_output_image_changed","flint_chart_specification_invalid","flint_chart_author_description_invalid","ValueError","RuntimeError","TypeError","KeyError","CalledProcessError","StdioTransportError","TimeoutError","OTHER"]
    }
    for line in out.splitlines():
        key,_,value=line.partition("=")
        if key in allowed and value in allowed[key]:status(key,value)
    return code==0 and all(q.results.values())

def main():
    if not admit():
        status("ADMISSION","FAIL");return 1
    status("ADMISSION","PASS")
    token=os.environ.pop("IWXA_TEMP_READ_TOKEN","")
    root=Path(tempfile.mkdtemp(prefix="iwxa-agent065-flint-",dir=os.environ["RUNNER_TEMP"]))
    ok=False
    try:
        q=Qualification(root)
        ok=run(q,token)
    except Exception:
        status("QUALIFICATION","ERROR")
    finally:
        del token
        clean=cleanup_private(root)
        status("PRIVATE_CLEANUP","PASS" if clean else "FAIL")
    status("SOURCE_QUALIFICATION","PASS" if ok and clean else "FAIL")
    status("INSTALLED_ACCEPTED","false")
    return 0 if ok and clean else 1

if __name__=="__main__":sys.exit(main())
