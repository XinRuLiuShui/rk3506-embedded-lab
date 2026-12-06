// SPDX-License-Identifier: GPL-2.0
/*
 * aht20.c —— AHT20/AHT10 温湿度传感器的 Linux I2C 客户端驱动
 *
 * 功能：
 *   - 通过 i2c_driver 注册到 I2C 子系统
 *   - 支持设备树 compatible = "xinru,aht20"
 *   - 也支持 i2c_device_id "aht20"（可用 new_device 手动实例化）
 *   - 用 hwmon 暴露 temp1_input / humidity1_input
 *
 * 测试（不改设备树）：
 *   insmod aht20.ko
 *   echo aht20 0x38 > /sys/bus/i2c/devices/i2c-0/new_device
 *   cat /sys/class/hwmon/hwmonX/temp1_input
 *   cat /sys/class/hwmon/hwmonX/humidity1_input
 *   echo 0x38 > /sys/bus/i2c/devices/i2c-0/delete_device
 *   rmmod aht20
 *
 * 设备树方式：
 *   &i2c0 {
 *       aht20@38 {
 *           compatible = "xinru,aht20";
 *           reg = <0x38>;
 *       };
 *   };
 */

#include <linux/delay.h>
#include <linux/err.h>
#include <linux/hwmon.h>
#include <linux/i2c.h>
#include <linux/init.h>
#include <linux/jiffies.h>
#include <linux/kernel.h>
#include <linux/math64.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/slab.h>

#define AHT20_CMD_INIT_AHT10	0xE1
#define AHT20_CMD_INIT_AHT20	0xBE
#define AHT20_CMD_TRIGGER	0xAC
#define AHT20_CMD_SOFT_RESET	0xBA

struct aht20_data {
	struct i2c_client *client;
	struct mutex lock;
	unsigned long last_jiffies;
	int temp_milli;		/* 毫摄氏度 */
	int humi_milli;		/* 毫百分比 */
};

static int aht20_init_chip(struct i2c_client *client)
{
	static const u8 cmds[][3] = {
		{ AHT20_CMD_INIT_AHT10, 0x08, 0x00 },
		{ AHT20_CMD_INIT_AHT20, 0x08, 0x00 },
	};
	u8 reset = AHT20_CMD_SOFT_RESET;
	size_t i;

	/* 有些模块上电后湿度卡在 100%，软复位一次 */
	i2c_master_send(client, &reset, 1);
	msleep(20);

	for (i = 0; i < ARRAY_SIZE(cmds); i++) {
		u8 status = 0;
		int ret;

		ret = i2c_master_send(client, cmds[i], 3);
		if (ret != 3)
			continue;

		msleep(50);
		ret = i2c_master_recv(client, &status, 1);
		if (ret != 1)
			continue;

		if (status & 0x08) {
			dev_info(&client->dev,
				 "init OK with 0x%02X (status 0x%02X)\n",
				 cmds[i][0], status);
			return 0;
		}
	}

	return -ENODEV;
}

static int aht20_read_raw(struct i2c_client *client,
			  int *temp_milli, int *humi_milli)
{
	u8 trigger[3] = { AHT20_CMD_TRIGGER, 0x33, 0x00 };
	u8 data[6];
	u32 raw_h, raw_t;
	int ret;

	ret = i2c_master_send(client, trigger, 3);
	if (ret != 3)
		return ret < 0 ? ret : -EIO;

	msleep(80);

	ret = i2c_master_recv(client, data, 6);
	if (ret != 6)
		return ret < 0 ? ret : -EIO;

	if (data[0] & 0x80)
		return -EBUSY;

	raw_h = ((u32)data[1] << 12) | ((u32)data[2] << 4) | (data[3] >> 4);
	raw_t = (((u32)data[3] & 0x0F) << 16) |
		((u32)data[4] << 8) | data[5];

	*humi_milli = (int)div_u64((u64)raw_h * 100000, 1048576);
	*temp_milli = (int)(div_s64((s64)raw_t * 200000, 1048576) - 50000);
	return 0;
}

static int aht20_update(struct aht20_data *data)
{
	int temp, humi, ret;

	if (data->last_jiffies &&
	    time_before(jiffies, data->last_jiffies + msecs_to_jiffies(1000)))
		return 0;

	ret = aht20_read_raw(data->client, &temp, &humi);
	if (ret)
		return ret;

	data->temp_milli = temp;
	data->humi_milli = humi;
	data->last_jiffies = jiffies;
	return 0;
}

static umode_t aht20_is_visible(const void *drvdata,
				enum hwmon_sensor_types type,
				u32 attr, int channel)
{
	if (type == hwmon_temp && attr == hwmon_temp_input)
		return 0444;
	if (type == hwmon_humidity && attr == hwmon_humidity_input)
		return 0444;
	return 0;
}

static int aht20_hwmon_read(struct device *dev,
			    enum hwmon_sensor_types type,
			    u32 attr, int channel, long *val)
{
	struct aht20_data *data = dev_get_drvdata(dev);
	int ret;

	mutex_lock(&data->lock);
	ret = aht20_update(data);
	if (!ret) {
		if (type == hwmon_temp && attr == hwmon_temp_input)
			*val = data->temp_milli;
		else if (type == hwmon_humidity &&
			 attr == hwmon_humidity_input)
			*val = data->humi_milli;
		else
			ret = -EOPNOTSUPP;
	}
	mutex_unlock(&data->lock);

	return ret;
}

static const struct hwmon_ops aht20_hwmon_ops = {
	.is_visible	= aht20_is_visible,
	.read		= aht20_hwmon_read,
};

static const struct hwmon_channel_info *aht20_info[] = {
	HWMON_CHANNEL_INFO(temp, HWMON_T_INPUT),
	HWMON_CHANNEL_INFO(humidity, HWMON_H_INPUT),
	NULL
};

static const struct hwmon_chip_info aht20_chip_info = {
	.ops	= &aht20_hwmon_ops,
	.info	= aht20_info,
};

static int aht20_probe(struct i2c_client *client,
		       const struct i2c_device_id *id)
{
	struct aht20_data *data;
	struct device *hwmon;
	int ret;

	(void)id;

	if (!i2c_check_functionality(client->adapter, I2C_FUNC_I2C))
		return -EOPNOTSUPP;

	data = devm_kzalloc(&client->dev, sizeof(*data), GFP_KERNEL);
	if (!data)
		return -ENOMEM;

	data->client = client;
	mutex_init(&data->lock);
	i2c_set_clientdata(client, data);

	ret = aht20_init_chip(client);
	if (ret) {
		dev_err(&client->dev, "AHT20 init failed: %d\n", ret);
		return ret;
	}

	hwmon = devm_hwmon_device_register_with_info(&client->dev, "aht20",
						     data, &aht20_chip_info,
						     NULL);
	if (IS_ERR(hwmon)) {
		ret = PTR_ERR(hwmon);
		dev_err(&client->dev, "hwmon register failed: %d\n", ret);
		return ret;
	}

	dev_info(&client->dev, "AHT20 probed at 0x%02x\n", client->addr);
	return 0;
}

static void aht20_remove(struct i2c_client *client)
{
	dev_info(&client->dev, "AHT20 removed\n");
}

static const struct of_device_id aht20_of_match[] = {
	{ .compatible = "xinru,aht20" },
	{ }
};
MODULE_DEVICE_TABLE(of, aht20_of_match);

static const struct i2c_device_id aht20_id[] = {
	{ "aht20", 0 },
	{ }
};
MODULE_DEVICE_TABLE(i2c, aht20_id);

static struct i2c_driver aht20_driver = {
	.driver = {
		.name		= "aht20",
		.of_match_table	= aht20_of_match,
	},
	.probe		= aht20_probe,
	.remove		= aht20_remove,
	.id_table	= aht20_id,
};
module_i2c_driver(aht20_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("XinRuLiuShui");
MODULE_DESCRIPTION("AHT20/AHT10 I2C driver with hwmon");
MODULE_VERSION("0.1");
