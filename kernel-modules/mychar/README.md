# mychar —— 字符设备驱动

这是 M3 的练习：自己实现 `/dev/mychar` 背后那一层。

## 演示的内容

- `alloc_chrdev_region` / `cdev_init` / `cdev_add`
- `file_operations`：`open` / `release` / `read` / `write` / `unlocked_ioctl`
- `copy_to_user` / `copy_from_user`
- `class_create` + `device_create` 自动创建 `/dev/mychar`
- `mutex` 保护共享缓冲区
- `module_param(buf_size, uint, 0444)`

## 编译

```bash
cd /home/cien/projects/embedded/rk3506/kernel-modules/mychar
./build.sh
# Docker 权限报错时：
# sg docker -c './build.sh'
```

产出：

```text
mychar.ko
test/mychar_test
```

## 部署和测试

```bash
scp mychar.ko test/mychar_test root@192.168.1.10:/tmp/

ssh root@192.168.1.10 '
  insmod /tmp/mychar.ko
  ls -l /dev/mychar
  /tmp/mychar_test
  echo "hello from echo" > /dev/mychar
  cat /dev/mychar
  dmesg | tail -8
  rmmod mychar
'
```

预期：

```text
wrote 21 bytes
read back (21): hello from userspace
buffer size: 256
open count: 1
cleared
hello from echo
```

`dmesg` 里能看到：

```text
mychar: loaded, major=..., minor=0, buf_size=256
mychar: open by mychar_test (pid ...), opens=1
mychar: release, opens=0
...
mychar: unloaded
```

## ioctl 命令

| 命令 | 方向 | 作用 |
| --- | --- | --- |
| `MYCHAR_IOC_GET_SIZE` | 内核 → 用户 | 返回缓冲区大小 |
| `MYCHAR_IOC_GET_OPENS` | 内核 → 用户 | 返回当前打开计数 |
| `MYCHAR_IOC_CLEAR` | 无参数 | 清空缓冲区 |

用户态定义必须和驱动完全一致：

```c
#define MYCHAR_IOC_MAGIC      'k'
#define MYCHAR_IOC_GET_SIZE   _IOR(MYCHAR_IOC_MAGIC, 1, int)
#define MYCHAR_IOC_GET_OPENS  _IOR(MYCHAR_IOC_MAGIC, 2, int)
#define MYCHAR_IOC_CLEAR      _IO(MYCHAR_IOC_MAGIC, 3)
```

## 用户态到驱动的路径

```text
open("/dev/mychar")   → 内核 chrdev_open → mychar_fops.open
write(fd, ...)        → vfs_write → mychar_fops.write → copy_from_user
read(fd, ...)         → vfs_read  → mychar_fops.read  → copy_to_user
ioctl(fd, ...)        → vfs_ioctl → mychar_fops.unlocked_ioctl
close(fd)             → mychar_fops.release
```

`/dev/i2c-0` 也是一样：它背后是 `i2c-dev` 驱动注册的 `file_operations`。
你现在写的 `mychar`，就是那个位置的一个最小版本。

## 清理

```bash
./build.sh clean
```
