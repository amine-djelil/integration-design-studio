"""Real loopback HTTP + transactional SQLite fixture; strictly synthetic destinations.

Two wire contracts are test protocols, NOT Workato/Boomi implementations.
"""
from contextlib import contextmanager
import hashlib
import http.client
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json
import socket
import sqlite3
import threading
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()


class Destination:
    def __init__(self, directory, plan=(), opaque_query=False):
        self.db = sqlite3.connect(str(directory / 'destination.sqlite'), check_same_thread=False)
        self.db.execute('CREATE TABLE effects(identity TEXT PRIMARY KEY, fingerprint TEXT, payload TEXT)')
        self.lock = threading.Lock(); self.plan = list(plan); self.posts = 0; self.queries = 0
        self.opaque_query = opaque_query; self.log = []

    def effect(self, identity, payload):
        with self.lock:
            self.posts += 1
            action = self.plan.pop(0) if self.plan else 'ok'
            if action == '503-no-effect':
                self.log.append({'operation': 'POST', 'action': action, 'effect': False})
                return 503, {'effect': 'none'}, False
            if action in ('400', '403', '422'):
                self.log.append({'operation': 'POST', 'action': action, 'effect': False})
                return int(action), {'effect': 'none'}, False
            current = self.db.execute('SELECT fingerprint FROM effects WHERE identity=?',(identity,)).fetchone()
            hashed = fingerprint(payload)
            if current and current[0] != hashed:
                self.log.append({'operation': 'POST', 'action': 'conflict', 'effect': False})
                return 409, {'effect': 'conflict'}, False
            created = current is None
            if created:
                self.db.execute('INSERT INTO effects VALUES(?,?,?)',(identity,hashed,encode(payload).decode()))
                self.db.commit()
            self.log.append({'operation': 'POST', 'action': action, 'effect': created, 'payload_sha256': hashed})
            return (500 if action == '500-unknown-effect' else 200), {'effect': 'recorded', 'created': created}, action == 'lost-after-commit'

    def query(self, identity):
        with self.lock:
            self.queries += 1
            if self.opaque_query:
                self.log.append({'operation':'GET','effect':'UNKNOWN'})
                return 503, {'state':'UNKNOWN'}
            row = self.db.execute('SELECT fingerprint,payload FROM effects WHERE identity=?',(identity,)).fetchone()
            self.log.append({'operation':'GET','effect':'FOUND' if row else 'ABSENT'})
            return (200, {'state':'FOUND','fingerprint':row[0],'payload':json.loads(row[1])}) if row else (404, {'state':'ABSENT'})

    def rows(self):
        return [{'identity':r[0], 'fingerprint':r[1], 'payload':json.loads(r[2])}
                for r in self.db.execute('SELECT * FROM effects ORDER BY identity')]


@contextmanager
def destination(directory, plan=(), opaque_query=False):
    fixture = Destination(directory, plan, opaque_query)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,status,body):
            raw=encode(body);self.send_response(status);self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            value=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if self.path == '/v1/effect': identity,payload=value['key'],value['payload']
            elif self.path == '/v2/effect': identity,payload=value['identity'],value['data']
            else: return self.reply(404,{})
            status,result,drop=fixture.effect(identity,payload)
            if drop:
                self.connection.shutdown(socket.SHUT_RDWR);self.connection.close();return
            self.reply(status, result if self.path.startswith('/v1') else {'outcome':result})
        def do_GET(self):
            parsed=urlsplit(self.path)
            if parsed.path != '/effect': return self.reply(404,{})
            status,body=fixture.query(parse_qs(parsed.query)['key'][0]);self.reply(status,body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True
    thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.01},daemon=True);thread.start()
    try: yield fixture,server.server_port
    finally: server.shutdown();server.server_close();thread.join();fixture.db.close()


def call(port, method, path, value=None, adapter='v1'):
    """Two independent standard-library HTTP clients and distinct body envelopes."""
    raw = None if value is None else encode(value)
    if adapter == 'v1':
        connection=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
        try:
            connection.request(method,path,body=raw,headers={'Content-Type':'application/json'})
            response=connection.getresponse();return response.status,json.loads(response.read())
        finally: connection.close()
    request=Request('http://127.0.0.1:'+str(port)+path,data=raw,method=method,headers={'Content-Type':'application/json'})
    try:
        with urlopen(request,timeout=2) as response:status,body=response.status,json.loads(response.read())
    except HTTPError as exc: status,body=exc.code,json.loads(exc.read())
    return status,body.get('outcome',body)


def mapped(case,payload):
    from iaf.payloads import validate_payload,apply_mapping
    data=case['input'];contract=data['values']['contract']['document']
    if validate_payload(payload,contract): return 'REJECTED_INPUT',None
    try: result=apply_mapping(payload,data['mapping']) if data['values']['transformation_required'] else deepcopy(payload)
    except Exception as exc:
        from iaf.model import FrameworkError
        if not isinstance(exc,FrameworkError):raise
        return 'REJECTED_MAPPING',None
    if data['output_contract'] and validate_payload(result,data['output_contract']):return 'REJECTED_OUTPUT',None
    return None,result


def execute(case,payload,port,directory,adapter='v1'):
    """Fixture realization of a single delivery; not a compiler or IAF runtime."""
    error,result=mapped(case,payload)
    if error:return {'state':error,'timeline':['input-or-mapping-rejected'],'adapter':adapter}
    data=case['input'];asynchronous=data['values']['preferred_pattern']=='durable-async'
    timeline=['validated-and-mapped']
    identity_fields=case.get('lab_identity',list(data['values']['contract']['document']['required'])[:1])
    identity=encode([payload[k] for k in identity_fields]).decode()
    if asynchronous:
        db=sqlite3.connect(str(directory/'outbox.sqlite'))
        db.execute('CREATE TABLE IF NOT EXISTS outbox(identity TEXT PRIMARY KEY, payload TEXT)')
        previous=db.execute('SELECT payload FROM outbox WHERE identity=?',(identity,)).fetchone()
        if previous and previous[0] != encode(result).decode():
            db.close();return {'state':'CONFLICT','timeline':timeline+['outbox:content-conflict'],'adapter':adapter,'attempts':0}
        db.execute('INSERT OR IGNORE INTO outbox VALUES(?,?)',(identity,encode(result).decode()));db.commit()
        timeline.append('persist:committed');db.close();timeline.append('receipt:acknowledged')
        # Read back through a new connection instead of keeping the original object.
        db=sqlite3.connect(str(directory/'outbox.sqlite'));stored=db.execute('SELECT payload FROM outbox WHERE identity=?',(identity,)).fetchone();db.close()
        result=json.loads(stored[0]);timeline.append('persist:reopened')
    state='HOLD';limit=data['behavior_values']['max_attempts'];attempts=0
    while attempts < limit:
        attempts+=1;timeline.append('http:post')
        try:
            body={'key':identity,'payload':result} if adapter=='v1' else {'identity':identity,'data':result}
            status,response=call(port,'POST','/'+adapter+'/effect',body,adapter)
        except (OSError,http.client.HTTPException,URLError):status,response=None,{}
        if status==200:state='COMPLETED';break
        if status is not None and 400 <= status < 500:state='CONFLICT' if status==409 else 'REJECTED_DESTINATION';break
        if status==503 and response.get('effect')=='none':timeline.append('retry:contract-confirmed-no-effect');continue
        timeline.append('reconciliation:query')
        qstatus,observed=call(port,'GET','/effect?'+urlencode({'key':identity}),adapter=adapter)
        if qstatus==200:
            state='COMPLETED' if observed['fingerprint']==fingerprint(result) else 'CONFLICT';break
        if qstatus==404 and observed.get('state')=='ABSENT':
            timeline.append('retry:authoritative-fixture-absence');continue
        state='HOLD';break
    if state=='COMPLETED' and not asynchronous:timeline.append('receipt:acknowledged')
    return {'state':state,'timeline':timeline,'attempts':attempts,'adapter':adapter,'identity':identity,
            'mapped_payload':result,'platform_execution':'LOCAL_HTTP_SQLITE_FIXTURE_ONLY'}


def run_scenario(case,directory,adapter,name,plan,expected_state,posts,effects,opaque=False,invalid=False):
    directory.mkdir(parents=True)
    sample=case['input']['samples'][1 if invalid else 0]
    payload=deepcopy(sample['payload'])
    with destination(directory,plan,opaque) as (fixture,port):
        actual=execute(case,payload,port,directory,adapter)
        rows=fixture.rows()
        if (actual['state'],fixture.posts,len(rows)) != (expected_state,posts,effects):
            raise AssertionError((case['id'],adapter,name,actual,fixture.posts,rows))
        if effects:
            oracle=case['input']['samples'][0]['expected_output'] if case['input']['values']['transformation_required'] else case['input']['samples'][0]['payload']
            if any(r['payload']!=oracle for r in rows):raise AssertionError('Destination effect differs from the fixture oracle')
        timeline=actual['timeline']
        if case['input']['values']['preferred_pattern']=='durable-async' and not invalid:
            if not timeline.index('persist:committed') < timeline.index('receipt:acknowledged') < timeline.index('http:post'):
                raise AssertionError('Receipt preceded persistence or did not precede async delivery')
        return {'name':name,'status':'PASS','actual':actual,'posts':fixture.posts,'queries':fixture.queries,
                'effects':rows,'destination_log':fixture.log,'execution_scope':'loopback synthetic HTTP and SQLite'}
