#!/usr/bin/env python3
"""SHANZ Firecracker host worker. Run only on a dedicated Linux KVM host as root."""
import hashlib, hmac, http.client, json, os, shutil, signal, socket, subprocess
import sys, threading, time, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SERVICE="shanz-firecracker-microvm-worker"
PORT=int(os.environ.get("PORT","8787"))
API_TOKEN=os.environ.get("MICROVM_API_TOKEN","")
FIRECRACKER=os.environ.get("FIRECRACKER_BIN","/usr/local/bin/firecracker")
JAILER=os.environ.get("JAILER_BIN","/usr/local/bin/jailer")
KERNEL=Path(os.environ.get("MICROVM_KERNEL","/var/lib/shanz-microvm/vmlinux"))
ROOTFS=Path(os.environ.get("MICROVM_ROOTFS","/var/lib/shanz-microvm/guest-rootfs.ext4"))
JAILER_BASE=Path(os.environ.get("JAILER_BASE","/srv/jailer"))
GUEST_PORT=5000
GUEST_RAM_MIB=512
HOST_CGROUP_MEMORY=805306368
HOST_CGROUP_CPU="100000 100000"
JOB_TIMEOUT=26
MAX_BODY=64*1024
MAX_CODE=48*1024
MAX_OUTPUT=24*1024
SLOTS=threading.BoundedSemaphore(1)

def audit(event,**fields):
    row={"event":event,"service":SERVICE,"timestamp":datetime.now(timezone.utc).isoformat(),**fields}
    sys.stdout.write(json.dumps(row,separators=(",",":"),sort_keys=True)+"\n"); sys.stdout.flush()

class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self,path,timeout=2):
        super().__init__("localhost",timeout=timeout); self.path=path
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout); self.sock.connect(str(self.path))

def fc_api(sock_path,method,path,body=None,timeout=1):
    conn=UnixHTTPConnection(sock_path,timeout)
    data=None if body is None else json.dumps(body,separators=(",",":"))
    conn.request(method,path,body=data,headers={"Content-Type":"application/json"} if data else {})
    response=conn.getresponse(); raw=response.read(8192); status=response.status; conn.close()
    if status<200 or status>=300:
        raise RuntimeError("firecracker_api_"+str(status)+":"+raw[:200].decode("utf-8","replace"))
    return raw

def recv_line(sock,limit):
    data=bytearray()
    while len(data)<=limit:
        chunk=sock.recv(min(4096,limit+1-len(data)))
        if not chunk: break
        data.extend(chunk)
        if b"\n" in chunk: return bytes(data.partition(b"\n")[0])
    raise RuntimeError("guest_response_limit_or_disconnect")

def prepare_jail(job_id,uid,gid):
    root=JAILER_BASE/"firecracker"/job_id/"root"
    (root/"run").mkdir(parents=True,exist_ok=False)
    for src,dst in ((KERNEL,root/"vmlinux"),(ROOTFS,root/"rootfs.ext4")):
        if not src.is_file() or src.is_symlink(): raise RuntimeError("guest_image_missing_or_invalid")
        if not (src.stat().st_mode & 0o444): raise RuntimeError("guest_image_must_be_readable_by_jailer_uid")
        if src.stat().st_uid!=0 or src.stat().st_mode & 0o022:
            raise RuntimeError("guest_images_must_be_root_owned_and_not_group_or_world_writable")
        os.link(src,dst)
    os.chown(root,uid,gid); os.chown(root/"run",uid,gid)
    return root

def wait_api(sock_path,proc,deadline):
    while time.monotonic()<deadline:
        if proc.poll() is not None: raise RuntimeError("firecracker_exited_before_api_ready")
        if sock_path.exists():
            try: fc_api(sock_path,"GET","/version"); return
            except Exception: pass
        time.sleep(.05)
    raise TimeoutError("firecracker_api_start_timeout")

def connect_guest(vsock_path,deadline):
    last=None
    while time.monotonic()<deadline:
        sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); sock.settimeout(1)
        try:
            sock.connect(str(vsock_path)); sock.sendall(("CONNECT %d\n"%GUEST_PORT).encode("ascii"))
            if not recv_line(sock,128).startswith(b"OK "): raise RuntimeError("guest_vsock_rejected")
            sock.settimeout(10)
            return sock
        except Exception as exc:
            last=exc; sock.close(); time.sleep(.1)
    raise TimeoutError("guest_agent_not_ready:"+type(last).__name__)

def run_microvm(code,request_id):
    job_id=uuid.uuid4().hex
    uid=30000+(int(job_id[:4],16)%20000); gid=uid
    netns_name="shanz-"+job_id[:16]
    netns_path=Path("/run/netns")/netns_name
    root=None; proc=None; started=time.monotonic(); deadline=started+JOB_TIMEOUT
    try:
        subprocess.run(["ip","netns","add",netns_name],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(["ip","-n",netns_name,"link","set","lo","down"],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        root=prepare_jail(job_id,uid,gid)
        api=root/"run"/"firecracker.socket"; vsock=root/"run"/"vsock.sock"
        args=[JAILER,"--id",job_id,"--exec-file",FIRECRACKER,"--uid",str(uid),"--gid",str(gid),
              "--chroot-base-dir",str(JAILER_BASE),"--netns",str(netns_path),"--cgroup-version","2",
              "--cgroup","memory.max="+str(HOST_CGROUP_MEMORY),
              "--cgroup","cpu.max="+HOST_CGROUP_CPU,"--cgroup","pids.max=64",
              "--resource-limit","fsize=104857600","--resource-limit","no-file=256",
              "--new-pid-ns","--","--api-sock","/run/firecracker.socket"]
        proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,close_fds=True,start_new_session=True)
        wait_api(api,proc,min(deadline,time.monotonic()+5))
        fc_api(api,"PUT","/machine-config",{"vcpu_count":1,"mem_size_mib":GUEST_RAM_MIB,"smt":False})
        fc_api(api,"PUT","/boot-source",{"kernel_image_path":"/vmlinux",
              "boot_args":"reboot=k panic=1 pci=off quiet loglevel=1 systemd.volatile=state"})
        fc_api(api,"PUT","/drives/rootfs",{"drive_id":"rootfs","path_on_host":"/rootfs.ext4",
              "is_root_device":True,"is_read_only":True})
        fc_api(api,"PUT","/vsock",{"guest_cid":3,"uds_path":"/run/vsock.sock"})
        fc_api(api,"PUT","/actions",{"action_type":"InstanceStart"})
        if time.monotonic() >= deadline: raise TimeoutError("microvm_lifecycle_deadline_exceeded")
        guest=connect_guest(vsock,min(deadline,time.monotonic()+7))
        guest.settimeout(max(0.1,deadline-time.monotonic()))
        with guest:
            guest.sendall(json.dumps({"code":code},separators=(",",":")).encode("utf-8")+b"\n")
            response=json.loads(recv_line(guest,64*1024).decode("utf-8"))
        if not response.get("ok") or not isinstance(response.get("result"),dict):
            raise RuntimeError("guest_execution_failed")
        result=response["result"]; result["request_id"]=request_id; result["vm_id"]=job_id
        result["host_duration_ms"]=round((time.monotonic()-started)*1000,2)
        return result
    finally:
        if proc is not None:
            try: os.killpg(proc.pid,signal.SIGTERM); proc.wait(timeout=1)
            except Exception:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
        if root is not None: shutil.rmtree(root.parent,ignore_errors=True)
        subprocess.run(["ip","netns","del",netns_name],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

class Handler(BaseHTTPRequestHandler):
    server_version="SHANZ-MicroVM/1.0"
    def send_json(self,status,value):
        data=json.dumps(value,separators=(",",":"),ensure_ascii=False).encode("utf-8")
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(data))); self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff"); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path!="/health": self.send_json(404,{"ok":False,"error":"not_found"}); return
        ready=bool(API_TOKEN and os.access("/dev/kvm",os.R_OK|os.W_OK) and os.access(FIRECRACKER,os.X_OK) and os.access(JAILER,os.X_OK) and KERNEL.is_file() and ROOTFS.is_file())
        self.send_json(200,{"ok":True,"service":SERVICE,"backend":"firecracker-kvm","ready":ready,
            "network":"no-guest-nic","limits":{"vcpus":1,"memory_mib":GUEST_RAM_MIB,
            "lifecycle_budget_seconds":JOB_TIMEOUT,"guest_job_timeout_seconds":8,"source_bytes":MAX_CODE,"output_bytes":MAX_OUTPUT,"concurrency":1}})
    def do_POST(self):
        if self.path!="/v1/execute": self.send_json(404,{"ok":False,"error":"not_found"}); return
        supplied=self.headers.get("Authorization","")
        if not API_TOKEN or not hmac.compare_digest(supplied,"Bearer "+API_TOKEN):
            audit("job_denied",reason="service_auth_failed"); self.send_json(401,{"ok":False,"error":"unauthorized"}); return
        request_id=self.headers.get("X-Shanz-Request-ID","")[:64] or str(uuid.uuid4())
        try: length=int(self.headers.get("Content-Length","0"))
        except ValueError: length=0
        if length<=0 or length>MAX_BODY: self.send_json(413,{"ok":False,"error":"request_size_not_allowed"}); return
        try:
            body=json.loads(self.rfile.read(length).decode("utf-8"))
            code=body.get("code") if isinstance(body,dict) else None
            if not isinstance(code,str) or not code.strip() or len(code.encode("utf-8"))>MAX_CODE: raise ValueError()
        except (ValueError,UnicodeDecodeError):
            self.send_json(400,{"ok":False,"error":"invalid_request"}); return
        if not SLOTS.acquire(blocking=False):
            audit("job_rejected",request_id=request_id,reason="concurrency_limit")
            self.send_json(429,{"ok":False,"error":"runtime_busy","retry_after_seconds":2}); return
        started=time.monotonic(); fingerprint=hashlib.sha256(code.encode("utf-8")).hexdigest()
        audit("job_started",request_id=request_id,code_sha256=fingerprint)
        try:
            result=run_microvm(code,request_id)
            audit("job_finished",request_id=request_id,status="success",
                  duration_ms=round((time.monotonic()-started)*1000,2),vm_id=result.get("vm_id"))
            self.send_json(200,{"ok":True,"result":result})
        except Exception as exc:
            audit("job_finished",request_id=request_id,status="failed",error=type(exc).__name__,
                  duration_ms=round((time.monotonic()-started)*1000,2))
            self.send_json(503,{"ok":False,"error":"microvm_execution_failed","request_id":request_id})
        finally: SLOTS.release()
    def log_message(self,fmt,*args): sys.stdout.write(self.log_date_time_string()+" "+(fmt%args)+"\n")

if __name__=="__main__":
    if os.geteuid()!=0: raise SystemExit("host worker must run as root for Jailer/KVM setup")
    if len(API_TOKEN)<32: raise SystemExit("MICROVM_API_TOKEN must be a random secret of at least 32 characters")
    ThreadingHTTPServer(("127.0.0.1",PORT),Handler).serve_forever()
