# EXP_I2C1 正确引脚与 SAI1 冲突（参考，未应用）

原理图确认：

| 排针 | 芯片信号 | 引脚 | RMIO | pinctrl 标签 |
| --- | --- | --- | --- | --- |
| EXP_I2C1_SDA | SAI1_SDI | GPIO0_B3 | rm_io11 | `rm_io11_i2c1_sda` |
| EXP_I2C1_SCL | SAI1_SDO0 | GPIO0_B4 | rm_io12 | `rm_io12_i2c1_scl` |

**冲突**：GPIO0_B3/B4 同时是板载 SAI1 音频的数据脚（ES8388 codec）。
EXP_I2C1 和 SAI1 不能同时使用。

## 如果以后确实要用 EXP_I2C1

在 `kernel-6.1/arch/arm/boot/dts/vanxoak-hd-rk3506-evb-v1.dtsi` 中：

```dts
/* 让出 GPIO0_B3/B4 给 I2C1，代价是板载音频不可用 */
&sai1 {
	status = "disabled";
};

&i2c1 {
	clock-frequency = <100000>;
	pinctrl-names = "default";
	pinctrl-0 = <&rm_io11_i2c1_sda &rm_io12_i2c1_scl>;
	status = "okay";
};
```

然后：

```bash
cd /home/cien/projects/embedded/rk3506/sdk/rk3506_linux6.1_sdk_v1.2.0_evb
./build.sh kernel && ./build.sh firmware
# 烧 boot.img
```

## 当前决策

项目使用 **I2C0（EXP_I2C0）**，保留音频，不需要应用本文档的改动。

之前错误地使用了 rm_io1/rm_io3，已存档在：

```text
patches/experiments/i2c1-rm-io1-rm-io3-wrong-pins.patch
```
