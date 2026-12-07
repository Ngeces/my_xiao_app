#include <zephyr/kernel.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>

#define DEVICE_NAME "XIAO-TEST"

#define BT_UUID_XIAO_SERVICE \
    BT_UUID_DECLARE_128(BT_UUID_128_ENCODE( \
        0x12345678, 0x1234, 0x5678, 0x1234, 0x56789abcdef0))

#define BT_UUID_XIAO_DATA \
    BT_UUID_DECLARE_128(BT_UUID_128_ENCODE( \
        0x12345678, 0x1234, 0x5678, 0x1234, 0x56789abcdef1))

static uint8_t data_value[] = "Hello from XIAO!";


static ssize_t read_data(struct bt_conn *conn,
                         const struct bt_gatt_attr *attr,
                         void *buf,
                         uint16_t len,
                         uint16_t offset)
{
    return bt_gatt_attr_read(
        conn,
        attr,
        buf,
        len,
        offset,
        data_value,
        sizeof(data_value) - 1
    );
}


static ssize_t write_data(struct bt_conn *conn,
                          const struct bt_gatt_attr *attr,
                          const void *buf,
                          uint16_t len,
                          uint16_t offset,
                          uint8_t flags)
{
    if (offset != 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET);
    }

    if (len >= sizeof(data_value)) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    }

    memcpy(data_value, buf, len);
    data_value[len] = '\0';

    printk("Received: %s\n", data_value);

    return len;
}


BT_GATT_SERVICE_DEFINE(xiao_service,
    BT_GATT_PRIMARY_SERVICE(BT_UUID_XIAO_SERVICE),

    BT_GATT_CHARACTERISTIC(
        BT_UUID_XIAO_DATA,
        BT_GATT_CHRC_READ | BT_GATT_CHRC_WRITE,
        BT_GATT_PERM_READ | BT_GATT_PERM_WRITE,
        read_data,
        write_data,
        NULL
    )
);


/*
 * IMPORTANT:
 * Keep these at file scope.
 */
static const struct bt_data ad[] = {
    BT_DATA_BYTES(
        BT_DATA_FLAGS,
        (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)
    ),
};

static const struct bt_data sd[] = {
    BT_DATA(
        BT_DATA_NAME_COMPLETE,
        DEVICE_NAME,
        sizeof(DEVICE_NAME) - 1
    ),
};


static void bt_ready(int err)
{
    if (err) {
        printk("Bluetooth initialization failed: %d\n", err);
        return;
    }

    printk("Bluetooth initialized\n");

    err = bt_le_adv_start(
        BT_LE_ADV_CONN_FAST_1,
        ad,
        ARRAY_SIZE(ad),
        sd,
        ARRAY_SIZE(sd)
    );

    if (err) {
        printk("Advertising failed: %d\n", err);
        return;
    }

    printk("Advertising started\n");
}


int main(void)
{
    printk("Starting Bluetooth...\n");

    int err = bt_enable(bt_ready);

    if (err) {
        printk("bt_enable() failed: %d\n", err);
        return 0;
    }

    while (1) {
        k_sleep(K_SECONDS(1));
    }

    return 0;
}