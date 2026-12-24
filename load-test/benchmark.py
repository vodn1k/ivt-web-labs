"""Reproducible loopback-only ApacheBench benchmark with three repeats."""
import argparse,subprocess,time,urllib.request,json,re,platform,socket,csv,threading,random,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent

def parse_ab(text):
    def number(label):
        match=re.search(r'^'+re.escape(label)+r':\s+([\d.]+)',text,re.M)
        if not match:raise ValueError('Missing metric '+label)
        return float(match.group(1))
    def percentile(p):
        match=re.search(r'^\s*'+str(p)+r'%\s+(\d+)',text,re.M)
        return float(match.group(1)) if match else None
    return dict(rps=number('Requests per second'),duration_s=number('Time taken for tests'),completed=int(number('Complete requests')),failed=int(number('Failed requests')),p50_ms=percentile(50),p95_ms=percentile(95),p99_ms=percentile(99),non_2xx=int(re.search(r'Non-2xx responses:\s+(\d+)',text).group(1)) if 'Non-2xx responses:' in text else 0)

def wait_ready(url):
    for _ in range(150):
        try:
            with urllib.request.urlopen(url,timeout=.5) as r:
                if r.status==200:return
        except Exception:time.sleep(.1)
    raise RuntimeError('Server did not start '+url)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--requests',type=int,default=24);parser.add_argument('--repeats',type=int,default=3);args=parser.parse_args()
    if args.requests<4:parser.error('at least four requests')
    raw=OUT/'raw';raw.mkdir(exist_ok=True)
    environment={'recorded_at':time.strftime('%Y-%m-%d %H:%M:%S %z'),'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'machine':platform.machine(),'processor':subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip(),'logical_cpus':subprocess.check_output(['sysctl','-n','hw.logicalcpu'],text=True).strip(),'ab':subprocess.run(['/usr/sbin/ab','-V'],capture_output=True,text=True).stdout,'requests_per_run':args.requests,'repeats':args.repeats,'concurrency':[1,4],'workers':1,'seed':1153319,'iterations':10000000,'keepalive':False}
    (OUT/'environment.json').write_text(json.dumps(environment,ensure_ascii=False,indent=2))
    records=[];random.seed(1153319)
    for index,framework in enumerate(['fastapi','starlette','aiohttp']):
        port=18810+index;base=f'http://127.0.0.1:{port}'
        log=(raw/f'{framework}-server.log').open('w')
        server=subprocess.Popen([sys.executable,str(OUT/'apps.py'),framework,'--port',str(port)],stdout=log,stderr=log)
        try:
            wait_ready(base+'/')
            # Verify actual computation and warm each route before measuring.
            for endpoint in ['high_cpu_endpoint','high_cpu_endpoint_fixed']:
                with urllib.request.urlopen(base+'/'+endpoint,timeout=30) as response:
                    body=json.load(response);assert '49999995000000' in body['message']
            cases=[(endpoint,c,r) for r in range(1,args.repeats+1) for c in [1,4] for endpoint in ['high_cpu_endpoint','high_cpu_endpoint_fixed']]
            random.shuffle(cases)
            for endpoint,concurrency,repeat in cases:
                name=f'{framework}-{endpoint}-c{concurrency}-r{repeat}'
                cmd=['/usr/sbin/ab','-n',str(args.requests),'-c',str(concurrency),'-s','60','-g',str(raw/(name+'.tsv')),base+'/'+endpoint]
                started=time.time();run=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
                (raw/(name+'.txt')).write_text(run.stdout+'\nSTDERR:\n'+run.stderr)
                if run.returncode:raise RuntimeError(name+': '+run.stderr)
                row={'framework':framework,'endpoint':endpoint,'concurrency':concurrency,'repeat':repeat,'started_at_epoch':started,'command':cmd,**parse_ab(run.stdout)}
                records.append(row);(OUT/'results.json').write_text(json.dumps(records,indent=2));print(name,'RPS',row['rps'],'p95',row['p95_ms'],'failed',row['failed'],flush=True)
            # Separate mixed workload measures how CPU work delays lightweight GET /.
            for endpoint in ['high_cpu_endpoint','high_cpu_endpoint_fixed']:
                probes=[]
                command=['/usr/sbin/ab','-n','16','-c','4','-s','60',base+'/'+endpoint]
                stress=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                while stress.poll() is None:
                    before=time.perf_counter()
                    try:
                        with urllib.request.urlopen(base+'/',timeout=15) as response:response.read();status=response.status
                    except Exception:status=0
                    probes.append({'latency_ms':(time.perf_counter()-before)*1000,'status':status});time.sleep(.05)
                stdout,stderr=stress.communicate(timeout=5)
                (raw/f'{framework}-{endpoint}-mixed-ab.txt').write_text(stdout+'\n'+stderr)
                (raw/f'{framework}-{endpoint}-health-probes.json').write_text(json.dumps(probes,indent=2))
                print(framework,endpoint,'health probes',len(probes),flush=True)
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            log.close()
    with (OUT/'results.csv').open('w',newline='') as file:
        fields=[k for k in records[0] if k!='command'];writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader();writer.writerows({k:v for k,v in r.items() if k!='command'} for r in records)
    print('FINISHED',len(records),'measured runs',flush=True)
if __name__=='__main__':main()
