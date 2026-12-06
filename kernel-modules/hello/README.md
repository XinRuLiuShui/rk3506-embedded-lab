# hello_module

RK3506 内核模块第一个练习：加载/卸载 + `printk`。

## 编译

宿主机上：

```bash
cd /home/cien/projects/embedded/rk3506/kernel-modules/hello
./build.sh
# 如果 docker 权限报错：
# sg docker -c './build.sh'

# 清理
./build.sh clean
```

产物：

```text
hello.ko
```

> **不要直接在宿主机 `make`**。Makefile 默认的 `KDIR=/home/rk/sdk/kernel-6.1`
> 是容器内路径，宿主机上不存在；宿主机也缺少内核构建所需的工具。
> 统一用 `./build.sh` 在容器里编译。

## 部署到板子

```bash
scp hello.ko root@192.168.1.10:/tmp/

ssh root@192.168.1.10 '
  insmod /tmp/hello.ko
  dmesg | tail -5
  rmmod hello
  dmesg | tail -5
'
```

预期：

```text
hello: loaded
...
hello: unloaded
```

## 实际运行结果

```text
[ 298.079151] hello: loaded
[ 331.743622] hello: unloaded
```

## 参数与 /proc

加载时打印 5 次：

```bash
insmod hello.ko count=5
dmesg | tail -8
```

读取模块状态：

```bash
cat /proc/hello
# hello: count=5
# driver: rk3506 hello_module
```

卸载：

```bash
rmmod hello
# 之后 cat /proc/hello 会失败，因为节点已被移除
```

## 原理

- `module_init` / `module_exit` 注册加载和卸载函数
- `pr_info` 打印到内核日志，用户空间用 `dmesg` 看
- 模块必须用**目标板同版本内核**编译，`vermagic` 不匹配会 `insmod` 失败
- 这是 out-of-tree 模块：不需要重编整个内核，只要内核源码/配置已准备好

## 常见问题

| 现象 | 原因 |
| --- | --- |
| `invalid module format` | 内核版本/配置不匹配，检查 `uname -r` 和 `vermagic` |
| `Unknown symbol` | 依赖的内核符号没有导出，检查 `Module.symvers` |
| `Operation not permitted` | 没有 root 权限，或模块签名被强制（本内核未开） |
