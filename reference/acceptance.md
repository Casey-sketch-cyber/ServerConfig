# 验收用例与样本程序

以下记录部署时的检查方法，便于管理员审阅验收覆盖面。这里的权限验收会以多个身份在共享卷和主目录创建、写入、清理测试样本，CUDA 样例会占用 GPU。两者均不属于日常只读检查。请勿在生产服务器照抄执行。日常检查请使用仓库首页的 Python 客户端。

## 权限验收

每个测试样本执行六个操作。进入目录、列出目录、在顶层创建文件、在子目录创建文件、读取样本文件、追加样本文件。对五名成员分别比对允许与拒绝的结果。sudo 组和策略另查，不计入下面的 600 项。

| 样本位置 | 数量 | 期望 |
|---|---:|---|
| 机械盘数据、SSD 副本、权重 | 3 | 所有成员只读 |
| 两名教师分别创建的草稿 | 2 | 两名教师可相互编辑，学生不能进入 |
| 各成员项目成果区 | 5 | 本人与两名教师可编辑 |
| 各成员私人区 | 5 | 仅本人读写 |
| 各成员主目录 | 5 | 仅本人读写 |

20 组样本 × 5 名成员 × 6 项操作，共 600 项。所有权限测试以对应的普通用户身份进行。实际文件可能具有不同的所有者、权限掩码或历史 ACL，需要针对具体路径再检查。下方为历史验收代码，成员已替换为示例名。重做验收前必须独立核验卷标识、主目录挂载、既有项目、成员和 UID，安排维护窗口并审阅测试范围。测试进程异常终止时可能遗留样本，请按记录逐项确认。

<details>
<summary>展开历史权限测试代码</summary>

```python
#!/usr/bin/python3 -IB
"""Run as root on the configured server. No passwords or real data are needed."""
import grp
import json
import os
import pwd
import secrets
import subprocess
import sys

# Use one isolated interpreter per user and phase. Even cleanup runs as the
# original author. All directory walks refuse symlinks, including ancestors.
WORKER = r'''
import errno, json, os, pwd, secrets, sys
phase, user, jobs = json.load(sys.stdin)
assert os.geteuid() == pwd.getpwnam(user).pw_uid
os.umask(0o022)
dirs = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW
safe = os.O_NOFOLLOW | os.O_NONBLOCK
create = os.O_CREAT | os.O_EXCL | os.O_WRONLY | safe

def directory(path):
    base = os.open('/', dirs)
    try:
        for part in path.strip('/').split('/'):
            nxt = os.open(part, dirs, dir_fd=base)
            os.close(base)
            base = nxt
        return base
    except BaseException:
        os.close(base)
        raise

def identity(fd):
    st = os.fstat(fd)
    return [st.st_dev, st.st_ino]

def verify(fd, expected):
    if identity(fd) != expected:
        raise RuntimeError("test object changed; refusing to touch it")

def probe(path):
    base = directory(path)
    name = '.lab-write-' + secrets.token_hex(16)
    try:
        fd = os.open(name, create, 0o600, dir_fd=base)
        os.close(fd)
        try:
            os.unlink(name, dir_fd=base)
        except OSError as e:
            raise RuntimeError(f'cleanup {path}/{name}: {e}') from e
    finally:
        os.close(base)

def check_file(j, write):
    base = directory(j['path'] + '/' + j['tag'])
    try:
        verify(base, j['dir_id'])
        mode = (os.O_WRONLY | os.O_APPEND) if write else os.O_RDONLY
        fd = os.open('sample', mode | safe, dir_fd=base)
        try:
            verify(fd, j['file_id'])
            if write:
                os.write(fd, b'+')
            elif os.read(fd, len(j['tag'])) != j['tag'].encode('ascii'):
                raise RuntimeError('invalid sample contents')
        finally:
            os.close(fd)
    finally:
        os.close(base)

def enter(path, read):
    fd = directory(path)
    try:
        if read:
            os.close(os.open('.', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd))
        elif not os.access('.', os.X_OK, dir_fd=fd):
            raise PermissionError(errno.EACCES, 'cannot traverse')
    finally:
        os.close(fd)

def setup(j):
    base = directory(j['path'])
    try:
        os.mkdir(j['tag'], 0o777, dir_fd=base)
        folder = os.open(j['tag'], dirs, dir_fd=base)
        try:
            j['dir_id'] = identity(folder)
            fd = os.open('sample', create, 0o666, dir_fd=folder)
            try:
                j['file_id'] = identity(fd)
                os.write(fd, j['tag'].encode('ascii'))
            finally:
                os.close(fd)
        finally:
            os.close(folder)
    finally:
        os.close(base)

def cleanup(j):
    if 'dir_id' not in j:
        return
    base = directory(j['path'])
    try:
        folder = os.open(j['tag'], dirs, dir_fd=base)
        try:
            verify(folder, j['dir_id'])
            if 'file_id' in j:
                fd = os.open('sample', os.O_PATH | safe, dir_fd=folder)
                try:
                    verify(fd, j['file_id'])
                    os.unlink('sample', dir_fd=folder)
                finally:
                    os.close(fd)
        finally:
            os.close(folder)
        os.rmdir(j['tag'], dir_fd=base)
    finally:
        os.close(base)

errors, checks = [], 0
for j in jobs:
    path = j['path']
    try:
        if phase == 'setup':
            setup(j)
        elif phase == 'cleanup':
            cleanup(j)
        else:
            access = j['acl'].get(user, '-')
            read, write = access != '-', access == 'rw'
            nested = path + '/' + j['tag']
            operations = [
                ('enter', read, lambda: enter(path, False)),
                ('list', read, lambda: enter(path, True)),
                ('create', write, lambda: probe(path)),
                ('create_nested', write, lambda: probe(nested)),
                ('read_file', read, lambda: check_file(j, False)),
                ('append_file', write, lambda: check_file(j, True)),
            ]
            for op, allowed, action in operations:
                try:
                    action()
                    observed = True
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EPERM, errno.EROFS):
                        raise
                    observed = False
                checks += 1
                if allowed != observed:
                    errors.append(f"{user} {path} {op}: unexpected " +
                                  ("allow" if observed else "denial"))
    except Exception as exc:
        errors.append(f"{user} {phase} {path}/{j['tag']}: {exc}")
print(json.dumps([jobs, checks, errors]))
'''

def run(phase, user, jobs):
    cmd = ['/usr/bin/python3', '-I', '-B', '-c', WORKER]
    if user != 'root':
        cmd = ['/usr/sbin/runuser', '-u', user, '--'] + cmd
    result = subprocess.run(cmd, input=json.dumps([phase, user, jobs]), cwd='/',
                            env=ENV, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f'{phase} as {user} exited {result.returncode}: {result.stderr[-300:]}')
    return json.loads(result.stdout)

ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C', 'HOME': '/'}
teachers = ('teacher_a', 'teacher_b')
users = teachers + ('learner_a', 'learner_b', 'learner_c')
lab = '/mnt/lab'
if os.geteuid() != 0:
    sys.exit('FAIL root is required')
if not os.path.ismount('/mnt') or os.stat('/mnt').st_dev == os.stat('/').st_dev:
    sys.exit('FAIL missing separate /mnt data volume')
if not os.path.ismount('/srv/fast') and not os.path.isdir('/srv/fast/datasets'):
    sys.exit('FAIL missing SSD dataset directory')
uids = [pwd.getpwnam(u).pw_uid for u in users]
if len(set(uids)) != 5 or 0 in uids:
    sys.exit('FAIL expected five distinct non-root UIDs')
sudo = grp.getgrnam('sudo').gr_gid
errors = []
for u in users:
    member = sudo in os.getgrouplist(u, pwd.getpwnam(u).pw_gid)
    policy = subprocess.run(['/usr/bin/sudo', '-n', '-l', '-U', u, '--', '/usr/bin/id', '-u'],
                            env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if member != (u in teachers) or policy.returncode != (0 if u in teachers else 1):
        errors.append(f'{u} sudo membership={member}, policy exit={policy.returncode}')
print(('FAIL' if errors else 'PASS') + ' sudo group and effective policy (5 users)')

fixtures = {u: [] for u in ('root',) + users}
def add(owner, path, acl):
    fixtures[owner].append(dict(path=path, tag='.lab-acl-' + secrets.token_hex(16), acl=acl))

for path in (lab+'/datasets', '/srv/fast/datasets', lab+'/models'):
    add('root', path, dict.fromkeys(users, 'r'))
for teacher in teachers:
    add(teacher, lab+'/staging', dict.fromkeys(teachers, 'rw'))
for u in users:
    add(u, lab+'/projects/typhoon/'+u, dict.fromkeys(teachers+(u,), 'rw'))
    add(u, lab+'/users/'+u, {u: 'rw'})
    add(u, '/home/'+u, {u: 'rw'})

created = {}
try:
    for owner, jobs in fixtures.items():
        created[owner], _, errs = run('setup', owner, jobs)
        errors.extend(errs)
    ready = [j for jobs in created.values() for j in jobs if 'file_id' in j]
    print(f'Fixtures ready: {len(ready)}/20')
    for user in users:
        _, count, errs = run('verify', user, ready)
        errors.extend(errs)
        ok = not errs and count == 120
        if not ok and not errs:
            errors.append(f'{user}: incomplete checks {count}/120')
        print(('PASS' if ok else 'FAIL') + f' {user} ACL checks={count}, errors={len(errs)}')
finally:
    for owner, jobs in created.items():
        try:
            _, _, errs = run('cleanup', owner, jobs)
            errors.extend(errs)
        except Exception as exc:
            errors.append(f'cleanup failed for {owner}: {exc}')
    for msg in errors:
        print('FAIL', msg)
if errors:
    sys.exit(1)
print('PASS all fixtures removed; 600 ACL checks and five sudo policies verified')
```

</details>

## 单卡 CUDA 样例

部署时用 nvcc 按 sm_120 编译，在已约定的两个卡位分别通过 lab-run 验收。每次进程应只见一张卡，用 128 个样本拟合 y = 3x。返回码为 0 且拟合斜率与 3 的偏差小于 0.001 时通过。只覆盖单卡可见性、内核执行和结果回传。正式项目还要验证框架、依赖、并行通信及恢复训练。

<details>
<summary>展开 CUDA 样例</summary>

```cpp
#include <cuda_runtime.h>
#include <cmath>
#include <cstdio>
#define CHECK(x) do { cudaError_t ec=(x); if(ec!=cudaSuccess){fprintf(stderr,"%s\n",cudaGetErrorString(ec));return 1;} } while(0)
__global__ void fit(float *p){
  __shared__ float grad[128];
  unsigned i=threadIdx.x;
  float x=(i+1)/128.0f, y=3*x;
  for(int j=0;j<60;j++){
    grad[i]=2.0f*x*((*p)*x-y); __syncthreads();
    for(int h=64;h;h/=2){if(i<h)grad[i]+=grad[i+h];__syncthreads();}
    if(!i)*p-=0.5f*grad[0]/128;
    __syncthreads();
  }
}
int main(){
  int count=0; CHECK(cudaGetDeviceCount(&count));if(count!=1)return 2;
  char pci[32];CHECK(cudaDeviceGetPCIBusId(pci,sizeof(pci),0));
  float *p,v=0;CHECK(cudaMalloc(&p,sizeof(float)));CHECK(cudaMemset(p,0,sizeof(float)));
  fit<<<1,128>>>(p); CHECK(cudaGetLastError());CHECK(cudaDeviceSynchronize());
  CHECK(cudaMemcpy(&v,p,sizeof(float),cudaMemcpyDeviceToHost));CHECK(cudaFree(p));
  if(!(std::abs(v-3.0f)<0.001f))return 3;
  printf("PASS PCI=%s visible=%d slope=%.5f\n",pci,count,v);
}
```

</details>
