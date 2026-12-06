# aht20 —— AHT20/AHT10 I2C 客户端驱动

这是 M5 的核心：把用户空间对 AHT20 的访问，变成内核里的 I2C 客户端驱动。

## 驱动做了什么

```text
i2c_driver probe
  ├─ 软复位 0xBA
  ├─ 尝试 AHT10 0xE1 / AHT20 0xBE 初始化
  ├─ 注册 hwmon：temp1_input / humidity1_input
  └─ 每次读取触发 0xAC 0x33 0x00，等待 80ms，解析 6 字节
```

- `of_match_table`：`compatible = "xinru,aht20"`
- `i2c_device_id`：`"aht20"`，可以先用 `new_device` 手动实例化
- hwmon 值的单位：温度毫摄氏度、湿度毫百分比

## 编译

```bash
cd /home/cien/projects/embedded/rk3506/kernel-modules/aht20
./build.sh
# Docker 权限报错时：sg docker -c './build.sh'
```

## 实际运行结果（2026-12-06）

```text
/sys/bus/i2c/devices/0-0038/name       aht20
/sys/class/hwmon/hwmon1/name           aht20
/sys/class/hwmon/hwmon1/temp1_input    27771
/sys/class/hwmon/hwmon1/humidity1_input 99999
```

- `temp1_input=27771` 表示 27.771 °C
- `humidity1_input=99999` 表示 99.999 %（模块湿度输出异常，不是驱动解析问题）
- `rmmod aht20` 后 `hwmon1` 消失；设备树里的 `0-0038` 客户端仍保留

> BusyBox 的 `dmesg` 不支持 `dmesg tail -10`，请用 `dmesg | tail -10`。

## 先不改设备树的测试方式（备用）

```bash
scp aht20.ko root@192.168.1.10:/tmp/

ssh root@192.168.1.10 '
  insmod /tmp/aht20.ko
  echo aht20 0x38 > /sys/bus/i2c/devices/i2c-0/new_device

  for h in /sys/class/hwmon/hwmon*; do
    echo "$h $(cat $h/name 2>/dev/null)"
  done

  # 找到 name 为 aht20 的那个 hwmonX
  cat /sys/class/hwmon/hwmonX/temp1_input
  cat /sys/class/hwmon/hwmonX/humidity1_input

  echo 0x38 > /sys/bus/i2c/devices/i2c-0/delete_device
  rmmod aht20
'
```

预期：

```text
/sys/class/hwmon/hwmon2 aht20
27800
100000
```

- `temp1_input=27800` 表示 27.800 °C
- `humidity1_input=100000` 表示 100.000 %

> 当前 SDK 已经加入 `i2c0` 下的 `aht20@38` 节点，正常测试应直接 `insmod`
> 后由设备树自动 probe；只有没有设备树节点时才需要下面的 `new_device` 方式。

## 设备树方式

在 `kernel-6.1/arch/arm/boot/dts/vanxoak-hd-rk3506-evb-v1.dtsi` 末尾加入：

```dts
&i2c0 {
	aht20@38 {
		compatible = "xinru,aht20";
		reg = <0x38>;
	};
};
```

然后：

```bash
cd /home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb
./build.sh kernel
./build.sh firmware
```

烧 `boot.img`。重启后：

```bash
insmod /tmp/aht20.ko
dmesg | grep -i aht20
cat /sys/class/hwmon/hwmonX/temp1_input
```

设备树节点会被 I2C 核心自动实例化，驱动 `insmod` 后自动 probe，不再需要 `new_device`。

## 湿度 100% 的说明

目前模块原始数据是 `18 FF FF F6 ...`，湿度字段本身就是最大值，
所以 hwmon 也会显示 100000。这不是驱动解析问题，换一个模块再验证。

## 清理

```bash
./build.sh clean
```
