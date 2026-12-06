# 外部内核模块 Makefile
#
# 默认 KDIR / CROSS_COMPILE 是容器内的路径（/home/rk/sdk）。
# 宿主机请用 ./build.sh，不要直接 make；否则会找不到 /home/rk/sdk。
# 模块必须用板子同版本的内核源码编译（这里是 6.1.118）。

obj-m += hello.o

KDIR ?= /home/rk/sdk/kernel-6.1
ARCH ?= arm
CROSS_COMPILE ?= /home/rk/sdk/prebuilts/gcc/linux-x86/arm/gcc-arm-10.3-2021.07-x86_64-arm-none-linux-gnueabihf/bin/arm-none-linux-gnueabihf-

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) clean

.PHONY: all clean
