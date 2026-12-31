#!/usr/bin/env python3
"""Minimal Firecracker guest agent. Accepts one job over virtio-vsock, then exits."""
import json, os, resource, signal, socket, subprocess, sys, tempfile, time

PORT=5000
MAX_REQUEST=64*1024
MAX_RESPONSE=48*1024
MAX_CODE=48*1024
JOB_TIMEOUT=8
OUTPUT_LIMIT=24*1024
MEMORY_LIMIT=384*1024*1024
FILE_LIMIT=8*1024*1024

def recv_line(conn, limit):
    data=bytearray()
    while len(data)<=limit:
        chunk=conn.recv(min(4096, limit+1-len(data)))
        if not chunk: break
        data.extend(chunk)
        if b"\n" in chunk: return bytes(data.partition(b"\n")[0])
    raise ValueError("request_line_too_large_or_incomplete")

def apply_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    resource.setrlimit(resource.RLIMIT_AS,(MEMORY_LIMIT,MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_LIMIT,FILE_LIMIT))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_NPROC,(16,16))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.umask(0o077)

def execute(code):
    if not isinstance(code,str) or not code.strip(): raise ValueError("python_code_required")
    encoded=code.encode("utf-8")
    if len(encoded)>MAX_CODE: raise ValueError("python_source_limit_exceeded")
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="shanz-job-",dir="/tmp") as workdir:
        src=os.path.join(workdir,"job.py")
        out=os.path.join(workdir,"stdout.txt")
        err=os.path.join(workdir,"stderr.txt")
        with open(src,"xb") as f: f.write(encoded)
        with open(out,"wb") as stdout_file, open(err,"wb") as stderr_file:
            proc=subprocess.Popen(
                [sys.executable,"-I","-S","-B",src], cwd=workdir,
                env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","PYTHONIOENCODING":"utf-8"},
                stdin=subprocess.DEVNULL, stdout=stdout_file, stderr=stderr_file,
                close_fds=True, start_new_session=True, preexec_fn=apply_limits)
            timed_out=False
            try: proc.wait(timeout=JOB_TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out=True
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                proc.wait(timeout=2)
        def read_capped(path):
            with open(path,"rb") as f: raw=f.read(OUTPUT_LIMIT+1)
            return raw[:OUTPUT_LIMIT].decode("utf-8","replace"),len(raw)>OUTPUT_LIMIT
        stdout,st=read_capped(out)
        stderr,et=read_capped(err)
        return {"stdout":stdout,"stderr":stderr,"exit_code":proc.returncode,
                "timed_out":timed_out,"output_truncated":st or et,
                "duration_ms":round((time.monotonic()-started)*1000,2),
                "execution_mode":"firecracker_microvm_cpython"}

def main():
    server=socket.socket(socket.AF_VSOCK,socket.SOCK_STREAM)
    server.bind((getattr(socket,"VMADDR_CID_ANY",-1),PORT)); server.listen(1)
    conn,_=server.accept()
    with conn:
        req=json.loads(recv_line(conn,MAX_REQUEST).decode("utf-8"))
        result=execute(req.get("code"))
        response=json.dumps({"ok":True,"result":result},separators=(",",":")).encode()
        while len(response)>MAX_RESPONSE and (result.get("stdout") or result.get("stderr")):
            result["stdout"]=result.get("stdout","")[:len(result.get("stdout",""))//2]
            result["stderr"]=result.get("stderr","")[:len(result.get("stderr",""))//2]
            result["output_truncated"]=True
            response=json.dumps({"ok":True,"result":result},separators=(",",":")).encode()
        if len(response)>MAX_RESPONSE: response=b'{"ok":false,"error":"response_limit_exceeded"}'
        conn.sendall(response+b"\n")
    server.close()

if __name__=="__main__":
    try: main()
    except Exception as exc:
        sys.stderr.write("guest_agent_error="+type(exc).__name__+"\n")
        raise
