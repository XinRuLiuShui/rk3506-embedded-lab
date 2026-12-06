// SPDX-License-Identifier: GPL-2.0
/*
 * c-i2c.c —— 用 C 直接操作 /dev/i2c-0 读取 AHT20
 *
 * 这个程序是 Python 版 i2cbus.py 的 C 对照：
 *
 *   Python                          C
 *   ------------------------------  ------------------------------
 *   os.open("/dev/i2c-0", O_RDWR)   open("/dev/i2c-0", O_RDWR)
 *   fcntl.ioctl(fd, I2C_SLAVE, a)   ioctl(fd, I2C_SLAVE, a)
 *   os.write(fd, cmd)               write(fd, cmd, len)
 *   os.read(fd, n)                  read(fd, buf, n)
 *   time.sleep(0.08)                nanosleep(...)
 *
 * 编译：./build.sh
 * 运行：/tmp/c-i2c
 */

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#define I2C_SLAVE	0x0703
#define AHT20_ADDR	0x38
#define I2C_DEV		"/dev/i2c-0"

static void msleep(long ms)
{
	struct timespec ts;

	ts.tv_sec = ms / 1000;
	ts.tv_nsec = (ms % 1000) * 1000000L;
	nanosleep(&ts, NULL);
}

static int i2c_write(int fd, const uint8_t *buf, size_t len)
{
	ssize_t n = write(fd, buf, len);

	if (n != (ssize_t)len) {
		perror("write");
		return -1;
	}
	return 0;
}

static int i2c_read(int fd, uint8_t *buf, size_t len)
{
	size_t got = 0;

	while (got < len) {
		ssize_t n = read(fd, buf + got, len - got);

		if (n < 0) {
			perror("read");
			return -1;
		}
		if (n == 0) {
			fprintf(stderr, "read: short read\n");
			return -1;
		}
		got += n;
	}
	return 0;
}

static int aht20_init(int fd)
{
	static const uint8_t cmds[][3] = {
		{ 0xE1, 0x08, 0x00 },	/* AHT10 初始化 */
		{ 0xBE, 0x08, 0x00 },	/* AHT20 初始化 */
	};
	size_t i;

	for (i = 0; i < sizeof(cmds) / sizeof(cmds[0]); i++) {
		uint8_t status = 0;

		if (i2c_write(fd, cmds[i], sizeof(cmds[i])) < 0) {
			fprintf(stderr, "init 0x%02X rejected\n", cmds[i][0]);
			continue;
		}

		msleep(50);
		if (i2c_read(fd, &status, 1) < 0)
			continue;

		if (status & 0x08) {
			printf("AHT20 init OK (cmd 0x%02X, status 0x%02X)\n",
			       cmds[i][0], status);
			return 0;
		}

		fprintf(stderr, "init 0x%02X not calibrated (status 0x%02X)\n",
			cmds[i][0], status);
	}

	return -1;
}

static int aht20_read(int fd, double *temp, double *humi)
{
	static const uint8_t trigger[3] = { 0xAC, 0x33, 0x00 };
	uint8_t d[6];
	uint32_t raw_h, raw_t;

	if (i2c_write(fd, trigger, sizeof(trigger)) < 0)
		return -1;

	msleep(80);

	if (i2c_read(fd, d, sizeof(d)) < 0)
		return -1;

	if (d[0] & 0x80) {
		fprintf(stderr, "sensor busy (status 0x%02X)\n", d[0]);
		return -1;
	}

	raw_h = ((uint32_t)d[1] << 12) | ((uint32_t)d[2] << 4) | (d[3] >> 4);
	raw_t = (((uint32_t)d[3] & 0x0F) << 16) |
		((uint32_t)d[4] << 8) | d[5];

	*humi = raw_h * 100.0 / 1048576.0;
	*temp = raw_t * 200.0 / 1048576.0 - 50.0;
	return 0;
}

int main(void)
{
	int fd, i;

	fd = open(I2C_DEV, O_RDWR);
	if (fd < 0) {
		perror("open " I2C_DEV);
		return 1;
	}

	if (ioctl(fd, I2C_SLAVE, AHT20_ADDR) < 0) {
		perror("ioctl I2C_SLAVE");
		close(fd);
		return 1;
	}

	if (aht20_init(fd) < 0) {
		fprintf(stderr, "AHT20 init failed\n");
		close(fd);
		return 1;
	}

	for (i = 0; i < 5; i++) {
		double temp, humi;

		if (aht20_read(fd, &temp, &humi) < 0) {
			close(fd);
			return 1;
		}
		printf("%d: %.2f C, %.2f %%\n", i + 1, temp, humi);
		sleep(1);
	}

	close(fd);
	return 0;
}
