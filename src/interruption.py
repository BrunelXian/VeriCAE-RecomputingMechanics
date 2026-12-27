"""Real local process crash after computation, before the second receipt.

The parent owns the child and the open pipe. It terminates only that child
after receiving a fully flushed marker from a genuine in-flight transaction.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

from .dispatch import digest, now, read, write
from .hatchery import Hatchery
from .study import create_static, work, work_ready, seal

PY=[sys.executable,'-B','-E','-s','-X','utf8','-m','src.interruption']


def worker(base):
    with Hatchery(base) as h:
        work(h,h.claim('reference'))
        t=h.claim('solve')
        # Use the normal execution path until the exact collection boundary.
        def interrupt_here(task,instance):
            assert instance==t['instance']
            marker=dict(pid=os.getpid(),ppid=os.getppid(),at=now(),instance=instance,task=task,
                        staged=t['write_scope']+'/delivery.json',before=h.snapshot())
            write(h.base/'barrier.json',marker)
            print(json.dumps(dict(pid=os.getpid(),instance=instance)),flush=True)
            # Lab-only handshake. No production job sleeps or waits here.
            if sys.stdin.readline().strip()=='abort '+instance:
                os._exit(73)  # terminate this worker immediately, without unwinding or cleanup
            raise SystemExit(21)
        h.submit=interrupt_here
        work(h,t)


def restart(base):
    with Hatchery(base) as h:
        old=read(h.base/'barrier.json')
        death=read(h.base/'confirmed-exit.json')
        if old['pid']!=death['pid'] or death['returncode']==0 or os.getpid()==old['pid']:
            raise RuntimeError('wrong crash marker')
        lost=h.recover(old['instance'],reason='受控演练，求解完成、签收前令测试进程退出 73。')
        if lost!=['solve']:
            raise RuntimeError('unexpected recovery '+str(lost))
        interrupted=h.snapshot()
        h.retry('solve','新进程已确认原进程退出，重新求解，不接受未登记数据。')
        state=work_ready(h)
        try:
            h.submit('solve',old['instance'])
        except ValueError as e:
            late=str(e)
        else:
            raise RuntimeError('late result accepted')
        after=h.snapshot()
        correct=after['attempts'][0]
        unchanged=(correct==old['before']['attempts'][0] and digest(h.base/correct['artifact'])==correct['digest'])
        counts={k:sum(a['task']==k for a in after['attempts']) for k in state}
        old_values=read(h.base/old['staged'])['values']
        same=old_values==h.result('solve')['values']
        errors=h.verify()
        ok=(all(v=='done' for v in state.values()) and counts==dict(reference=1,solve=2,compare=1)
            and same and unchanged and not errors)
        write(h.base/'recovery.json',dict(restart_pid=os.getpid(),at=now(),interrupted=interrupted['status'],
            before=old['before']['status'],after=state,attempts=counts,first_receipt_unchanged=unchanged,
            first_receipt_hash=correct['digest'],recomputed_same_values=same,late_rejected=late,
            errors=errors,ok=ok,snapshot=seal(h)))
        if not ok:
            raise RuntimeError('recovery did not pass')


def demonstrate(root,case,run=None):
    with create_static(root,case,dict(params=case['params'],n=case['n']),run or 'restart-'+uuid4().hex[:10]) as h:
        base=h.base
    args=PY+['worker',str(base)]
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          encoding='utf-8') as child:
        try:
            # Avoid unbounded reads while the child is starting.
            from concurrent.futures import ThreadPoolExecutor
            pool=ThreadPoolExecutor(1)
            future=pool.submit(child.stdout.readline)
            line=future.result(timeout=15)
            if not line:
                raise RuntimeError('child stopped: '+child.stderr.read())
            msg=json.loads(line)
            barrier=read(base/'barrier.json')
            if not (msg['pid']==barrier['pid'] and child.pid in (barrier['pid'],barrier['ppid']) and
                    msg['instance']==barrier['instance'] and
                    barrier['before']['status']==dict(reference='done',solve='running',compare='waiting')
                    and (base/barrier['staged']).is_file() and child.poll() is None):
                raise RuntimeError('not at expected barrier')
            child.stdin.write('abort '+msg['instance']+'\n')
            child.stdin.flush()
            code=child.wait(timeout=8)
            if code!=73:
                raise RuntimeError('unexpected worker exit code')
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
            pool.shutdown(wait=True)
        write(base/'confirmed-exit.json',dict(pid=barrier['pid'],launcher_pid=child.pid,command=args,returncode=code,at=now(),
              parent=os.getpid(),action='supervisor pipe -> worker os._exit(73) before submit',stderr=child.stderr.read()))
    cmd=PY+['restart',str(base)]
    completed=subprocess.run(cmd,capture_output=True,encoding='utf-8',timeout=20)
    write(base/'restart-process.json',dict(command=cmd,exit_code=completed.returncode,at=now(),
          stdout=completed.stdout,stderr=completed.stderr))
    completed.check_returncode()
    return base


if __name__=='__main__':
    if len(sys.argv)==1:
        base=demonstrate('runs',read('inputs/B01.json'))
        print(base,read(base/'recovery.json'))
    elif sys.argv[1]=='worker':
        worker(sys.argv[2])
    elif sys.argv[1]=='restart':
        restart(sys.argv[2])
    else:
        raise SystemExit(2)
