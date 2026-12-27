#include "app_codex.h"
#include "snapshot.h"
#include "peach.h"
#include "usb_link.h"
#include <cstring>
#include <atomic>
#include <apps/common/common.h>
#include <assets/assets.h>
#include <hal/hal.h>
#include <stackchan/stackchan.h>
#include <esp_random.h>
#include <lwip/sockets.h>
#include <wifi_manager.h>
#include <cstdio>
#include <unistd.h>

namespace {
int receiver = -1;
char code[7], packet[6144];
lv_obj_t *panel, *heading, *notice, *listBox, *wifiButton, *names[30], *states[30];
std::atomic<bool> wifiRequested{false};
int rowCount;
codex::Snapshot data;
using codex::Gesture;
codex::Avatar avatar;
codex::ActivityBar bar;
codex::Reactions reactions;
uint32_t lastPacket;
bool online, needsInput;
int originalAngle;
std::string attention, completion;

lv_obj_t* label(int x, int y, int width, uint32_t color, lv_obj_t* parent = nullptr)
{
    auto* obj = lv_label_create(parent ? parent : panel);
    lv_obj_set_pos(obj, x, y);
    lv_obj_set_width(obj, width);
    lv_obj_set_style_text_font(obj, &lv_font_montserrat_16, 0);
    lv_obj_set_style_text_color(obj, lv_color_hex(color), 0);
    lv_label_set_long_mode(obj, LV_LABEL_LONG_MODE_SCROLL_CIRCULAR);
    lv_label_set_text(obj, "");
    return obj;
}

void waiting()
{
    online = false;
    reactions.pendingAsk = reactions.pendingDone = false;
    bar.update(0, 0);
    lv_obj_add_flag(listBox, LV_OBJ_FLAG_HIDDEN);
    if (receiver < 0) {
        lv_obj_remove_flag(wifiButton, LV_OBJ_FLAG_HIDDEN);
        lv_label_set_text(notice, "USB needs the Mac helper");
    } else {
        lv_obj_add_flag(wifiButton, LV_OBJ_FLAG_HIDDEN);
        lv_label_set_text_fmt(notice, "%s   /   %s", WifiManager::GetInstance().GetIpAddress().c_str(), code);
    }
}

void badge(lv_obj_t* obj, const std::string& state)
{
    uint32_t bg = 0xEEE6DA, fg = 0x655447;
    const char* symbol = LV_SYMBOL_PAUSE;
    if (state == "Working") {
        bg = 0xFFDFCD;
        fg = 0x873F2C;
        symbol = LV_SYMBOL_PLAY;
    } else if (state == "Done") {
        bg = 0xD2EFDF;
        fg = 0x155A48;
        symbol = LV_SYMBOL_OK;
    } else if (state == "Needs you") {
        bg = 0xFFE396;
        fg = 0x713C00;
        symbol = LV_SYMBOL_BELL;
    }
    std::string text = std::string(symbol) + " " + state;
    if (text == lv_label_get_text(obj)) return;
    lv_obj_set_style_bg_color(obj, lv_color_hex(bg), 0);
    lv_obj_set_style_text_color(obj, lv_color_hex(fg), 0);
    lv_label_set_text(obj, text.c_str());
}

void display_snapshot(const codex::Snapshot& data, uint32_t now)
{
    lastPacket = now;
    if (!online) lv_obj_scroll_to_y(listBox, 0, LV_ANIM_OFF);
    online = true;
    lv_obj_add_flag(wifiButton, LV_OBJ_FLAG_HIDDEN);
    lv_obj_remove_flag(listBox, LV_OBJ_FLAG_HIDDEN);
    bar.update(data.total, data.working);
    while (rowCount < data.total) {
        int i = rowCount++;
        names[i] = label(0, 6 + 32*i, 178, codex::ink, listBox);
        auto* obj = states[i] = label(184, 4 + 32*i, 104, codex::ink, listBox);
        lv_obj_set_style_text_font(obj, &lv_font_montserrat_14, 0);
        lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
        lv_obj_set_style_radius(obj, 12, 0);
        lv_obj_set_style_pad_ver(obj, 3, 0);
        lv_obj_set_style_text_align(obj, LV_TEXT_ALIGN_CENTER, 0);
    }
    for (int i = 0; i < rowCount; ++i) {
        if (i >= data.total) {
            lv_obj_add_flag(names[i], LV_OBJ_FLAG_HIDDEN);
            lv_obj_add_flag(states[i], LV_OBJ_FLAG_HIDDEN);
            continue;
        }
        lv_obj_remove_flag(names[i], LV_OBJ_FLAG_HIDDEN);
        lv_obj_remove_flag(states[i], LV_OBJ_FLAG_HIDDEN);
        if (data.names[i] != lv_label_get_text(names[i]))
            lv_label_set_text(names[i], data.names[i].c_str());
        badge(states[i], data.states[i]);
    }
    needsInput = data.waitingIndex >= 0;
    attention = needsInput ? "Needs you: " + data.names[data.waitingIndex] : "";
    completion = data.done.empty() ? "" : "Done: " + data.done;
    reactions.observe(data.askSequence, needsInput, data.sequence, !completion.empty());
}

void return_head()
{
    if (reactions.returning || reactions.active == Gesture::Idle) return;
    auto& motion = GetStackChan().motion();
    if (reactions.active == Gesture::Glance) motion.moveYawWithSpeed(originalAngle, 380);
    else motion.movePitchWithSpeed(originalAngle, 420);
    reactions.returning = true;
}

void update_reactions(uint32_t now)
{
    if (reactions.shouldReturn(now)) return_head();
    auto start = reactions.start(now);
    if (start == Gesture::Glance) {
        auto& motion = GetStackChan().motion();
        originalAngle = motion.getCurrentYawAngle();
        motion.moveYawWithSpeed(originalAngle + (originalAngle > 0 ? -140 : 140), 380);
    } else if (start == Gesture::Nod) {
        auto& motion = GetStackChan().motion();
        originalAngle = motion.getCurrentPitchAngle();
        motion.movePitchWithSpeed(originalAngle + (originalAngle > 450 ? -100 : 100), 420);
    }
    avatar.animate(now, reactions.active, now - reactions.started, online && needsInput);
    if (!online) return;
    const auto& text = needsInput && reactions.active != Gesture::Nod ? attention : completion;
    if (text != lv_label_get_text(notice)) lv_label_set_text(notice, text.c_str());
}
}

AppCodex::AppCodex()
{
    static auto icon = assets::get_image("icon_codex.bin");
    static uint32_t color = codex::peach;
    setAppInfo().name = launcherName;
    setAppInfo().icon = &icon;
    setAppInfo().userData = &color;
}

void AppCodex::onOpen()
{
    snprintf(code, sizeof(code), "%06u", unsigned(esp_random() % 1000000));
    LvglLockGuard lock;
    panel = lv_obj_create(lv_screen_active());
    lv_obj_remove_style_all(panel);
    lv_obj_set_size(panel, 320, 240);
    lv_obj_remove_flag(panel, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_color(panel, lv_color_hex(codex::cream), 0);
    lv_obj_set_style_bg_opa(panel, LV_OPA_COVER, 0);
    avatar.create(panel);
    bar.create(panel);
    heading = label(60, 9, 109, codex::ink);
    lv_obj_set_style_text_font(heading, &lv_font_montserrat_20, 0);
    lv_label_set_text(heading, "Stacky");
    notice = label(12, 202, 296, 0x86452D);
    lv_obj_set_style_text_font(notice, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_align(notice, LV_TEXT_ALIGN_CENTER, 0);
    listBox = lv_obj_create(panel);
    lv_obj_remove_style_all(listBox);
    lv_obj_set_pos(listBox, 16, 39);
    lv_obj_set_size(listBox, 298, 160);
    lv_obj_set_scroll_dir(listBox, LV_DIR_VER);
    rowCount = 0;
    wifiRequested = false;
    wifiButton = lv_button_create(panel);
    lv_obj_center(wifiButton);
    lv_label_set_text(lv_label_create(wifiButton), "Use Wi-Fi");
    lv_obj_add_event_cb(wifiButton, [](lv_event_t*) { wifiRequested = true; }, LV_EVENT_CLICKED, nullptr);
    reactions = {};
    waiting();
    view::create_home_indicator([this]() { close(); }, 0xD4BBA8, codex::cream);
}

void AppCodex::onRunning()
{
    if (wifiRequested.exchange(false) && receiver < 0) {
        GetHAL().startNetwork([](std::string_view msg) {
            LvglLockGuard lock;
            lv_label_set_text(notice, std::string(msg).c_str());
        });
        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_port = htons(47815);
        receiver = socket(AF_INET, SOCK_DGRAM, 0);
        if (receiver >= 0 && bind(receiver, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0) {
            ::close(receiver);
            receiver = -1;
        }
        LvglLockGuard lock;
        waiting();
        if (receiver < 0) lv_label_set_text(notice, "Wi-Fi socket unavailable");
    }
    uint32_t now = GetHAL().millis();
    auto* line = codex::receive_usb(now, code);
    int size = !line && receiver >= 0 ? recv(receiver, packet, sizeof(packet), MSG_DONTWAIT) : -1;
    bool valid = line ? data.parse(line, strlen(line), code)
                      : size > 0 && size < int(sizeof(packet)) && data.parse(packet, size, code);
    LvglLockGuard lock;
    if (valid) display_snapshot(data, now);
    if (online && now - lastPacket > 10000) waiting();
    update_reactions(now);
    GetStackChan().update();
    view::update_home_indicator();
}

void AppCodex::onClose()
{
    codex::stop_usb();
    if (receiver >= 0) ::close(receiver);
    receiver = -1;
    LvglLockGuard lock;
    return_head();
    view::destroy_home_indicator();
    lv_obj_delete(panel);
}
