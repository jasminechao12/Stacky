# Stacky Codex Agent Monitor

**v1.0.0** · Follow local Codex CLI sessions on an M5Stack StackChan K151 (CoreS3) from your Mac.

![Stacky shows five recent sessions, scrolls, glances for input and nods when a turn finishes](docs/stacky-demo.gif)

*16-second simulation using the firmware UI, sample sessions and illustrated head movements.*

Stacky shows five sessions at a time, most recently updated first. Drag to browse the
rest. Each green bar means one session is working. The default list follows the 15
most recent non-archived threads. Codex CLI doesn't reliably report which tabs are open.

- **Needs you** triggers a sideways glance and a question mark. Reply on your Mac.
- **Done** triggers a nod and two avatar hops. A turn has ended, even if the larger task continues.
- **Quiet** means a working session has gone 15 minutes without a log update.

## Get started

1. **Check your Mac.** From the repository root, run `python3 tools/codex_watch/watch.py --list`
   to preview your saved sessions privately. You can use Codex CLI without the Codex desktop app.
2. **Prepare the robot.** Follow the [build, backup and installation guide](tools/codex_watch/README.md#connect-stackchan).
   This unofficial firmware replaces the current image. If you already flashed Stacky, skip this step.
3. **Start the Mac helper.** Leave USB connected. From the repository root or the extracted
   `Stacky-K151` folder, run the following once on the Mac that hosts your sessions.

   ```sh
   python3 tools/codex_watch/install_mac.py
   ```

The helper starts at login and opens **Codex Monitor** from the launcher when connected.
You can also select the Codex icon manually. The monitor screen says **Stacky**.
USB monitoring needs a data cable and an awake Mac. No Wi-Fi, microSD card or API key is required.

[Setup and troubleshooting](tools/codex_watch/README.md) · [Pin sessions](tools/codex_watch/README.md#selection) · [Enable permission alerts](tools/codex_watch/README.md#optional-cli-permission-prompts) · [Use Wi-Fi](tools/codex_watch/README.md#wi-fi-fallback)

The Mac helper reads local Codex records and sends titles and status information to the
robot. Titles can contain prompt text. Use trusted devices and networks. The monitor
cannot approve requests or issue commands to Codex.

This community project uses the [Codex app icon](https://images.ctfassets.net/kftzwdyauwt9/YgXvGzKvVcDvpJGOFyroe/777616dd860276400c9c955688dce373/codex-app.png.png)
from [OpenAI](https://openai.com/codex/) to identify the integration. It is independent of OpenAI and M5Stack.

<details>
<summary>Upstream StackChan hardware, resources and credits</summary>

## StackChan Open-Source

<img src="https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1205/K151_stack_chan_main_pictures_01.webp" width="60%">

Here are StackChan related open-source resources, including source code of the StackChan firmware, remote controller firmware, mobile app (iOS and Android), and server. 

Update of this repo could be a little late than the released firmware and mobile app. 

----

<img src="https://cdn.shopify.com/s/files/1/0056/7689/2250/files/5a589623895f65487717894d9240f6b8.png" width="60%">

**StackChan is a super kawaii AI desktop robot co-created by M5Stack and the user community.** It uses the M5Stack **flagship IoT development kit [CoreS3](https://docs.m5stack.com/en/core/CoreS3)** as its main controller, powered by an ESP32-S3 SoC featuring a 240 MHz dual-core processor, with 16MB Flash and 8MB PSRAM onboard, and supporting Wi-Fi and BLE. The main unit also integrates a 2.0-inch capacitive touch display with a high-strength glass cover, a 0.3 MP camera, a proximity & ambient light sensor, a 9-axis IMU (accelerometer + gyroscope + magnetometer), a microSD card slot, a 1W speaker, dual microphones, and power/reset buttons. 

The **robot body**, connected to the main unit, includes a USB-C interface for power and data, a 550 mAh battery, two feedback servos (360-degree continuous rotation on the horizontal axis and 90-degree movement on the vertical axis), two rows totaling 12 RGB LEDs, infrared transmitter and receiver, a three-zone touch panel, and a full-featured NFC module. 

The **factory firmware** is feature-rich, including an AI Agent, lively and expressive animations, ESP-NOW wireless remote control, and online app downloads. It can connect to a mobile app for video viewing, remote avatar control, and more, and also supports online updates (OTA). The product also supports programming via Arduino, UiFlow2, and other methods, and can connect to various expansion units in the M5Stack ecosystem, making it easy to implement a wide range of custom functions. 

> ⚠️ Do not forcibly rotate any movable parts connected to the motors by hand when you are unsure whether the motors are powered and under control, as this may cause hardware damage. 

- Purchase link: [M5Stack Official Store](https://shop.m5stack.com/products/stackchan-kawaii-co-created-open-source-ai-desktop-robot) | [淘宝 Taobao](https://item.taobao.com/item.htm?id=1042238294510)

- Product document page: [English](https://docs.m5stack.com/en/StackChan) | [日本語](https://docs.m5stack.com/ja/StackChan) | [中文](https://docs.m5stack.com/zh_CN/StackChan)

- Board support package: https://github.com/m5stack/StackChan-BSP

Thank you to the contributors of the StackChan community, especially: 

| ![](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1205/avatar_stack_chan.jpg) | ![](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1205/avatar_takao.jpg) |
| -------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| [@stack_chan](https://x.com/stack_chan)                                          | [@mongonta555](https://x.com/mongonta555)                                   |
| Shinya Ishikawa                                                                  | Takao Akaki                                                                 |

</details>
