"""Source inventory and local asset checks, never print private content."""
import ast
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit, unquote
import sys

PRODUCT = {'adapters','automation','cells','config','desktop','providers','runtime','schemas','skills','surfaces','tools','webui','profiles','operational-skills','scripts','windows'}
ROUTES = ('Главная','Задачи','Диалоги','Проекты','Цепочки','Работа в организации','Файлы','Знания','Память',
          'Модели','Агенты','Программы','Интеграции','Навыки','Инструменты','Автоматизации','Согласования',
          'Восстановление','Рабочие области','Настройки','Домены','Профиль','Справка')

def audit_sources(q,status):
    counters=Counter()
    for name in q.files:
        p=q.src/name
        if p.suffix=='.py' and (p.parts[len(q.src.parts)] in PRODUCT or name.startswith('tests/')):
            counters['PYTHON_FILES']+=1
            try:
                tree=ast.parse(p.read_bytes(),filename='<source>')
                if name.split('/')[0] in PRODUCT:
                    for item in ast.walk(tree):
                        if isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef)):
                            counters['PYTHON_FUNCTIONS']+=1
                            if item.end_lineno and item.end_lineno-item.lineno+1>150:
                                counters['PYTHON_FUNCTIONS_OVER_150_LINES']+=1
            except (OSError,SyntaxError,ValueError):
                counters['PYTHON_SYNTAX_FAILURES']+=1
                status('PYTHON_SYNTAX_FILE_ORDINAL',q.coordinates[name])
        if p.suffix in ('.mjs','.js') and name.split('/')[0] in PRODUCT:
            counters['JAVASCRIPT_FILES']+=1
            code,_=q.run('JS_PARSE_'+str(q.coordinates[name]),['node','--check',p],timeout=30,report=False)
            if code:
                counters['JAVASCRIPT_SYNTAX_FAILURES']+=1
                status('JS_SYNTAX_FILE_ORDINAL',q.coordinates[name])
    for key in ('PYTHON_FILES','PYTHON_FUNCTIONS','PYTHON_FUNCTIONS_OVER_150_LINES','PYTHON_SYNTAX_FAILURES','JAVASCRIPT_FILES','JAVASCRIPT_SYNTAX_FAILURES'):
        status('AUDIT_'+key,counters[key])
    workbench=(q.src/'desktop/src/workbench.tsx').read_text(encoding='utf-8')
    # This proves presence of a branch in source, not clickability or usability.
    branches=set(re.findall(r"page==='([^']+)'",workbench))
    covered=sum(route in branches for route in ROUTES)
    status('AUDIT_STATIC_ROUTE_BRANCHES',covered)
    status('AUDIT_STATIC_ROUTE_EXPECTED',len(ROUTES))
    return counters['PYTHON_SYNTAX_FAILURES']==0 and counters['JAVASCRIPT_SYNTAX_FAILURES']==0 and covered==len(ROUTES)

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs=[]
        self.comments=0
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if value and (name=='src' or (name=='href' and tag=='link')):
                self.refs.append(value)
    def handle_comment(self,data):
        self.comments+=1

def audit_assets(root):
    root=Path(root)
    dist=root/'desktop/dist'
    web=root/'webui'
    rows=Counter()
    for folder in (dist,web):
        if not folder.is_dir():
            rows['missing']+=1
            continue
        for p in folder.rglob('*'):
            if not p.is_file():continue
            if folder==dist:
                rows['dist_files']+=1
                rows['dist_bytes']+=p.stat().st_size
                if p.suffix=='.map':rows['maps']+=1
            if p.suffix.lower()=='.html':
                parser=Assets()
                parser.feed(p.read_text(encoding='utf-8-sig'))
                rows['html']+=1
                if folder==dist:rows['compiled_html_comments']+=parser.comments
                for raw in parser.refs:
                    u=urlsplit(raw)
                    if u.scheme or u.netloc or not u.path:continue
                    path=unquote(u.path)
                    if path.startswith('/desktop/'):
                        target=dist/path[len('/desktop/'):]
                        owner=dist
                    elif path.startswith('/'):
                        target=web/path.lstrip('/')
                        owner=web
                    else:
                        target=p.parent/path
                        owner=folder
                    rows['local_refs']+=1
                    if not target.resolve().is_relative_to(owner.resolve()) or not target.is_file():
                        rows['missing']+=1
    return rows
