#pragma once
#include <lvgl.h>
#include "reactions.h"

namespace codex {
constexpr uint32_t cream = 0xFFF9EF, ink = 0x3C3433, peach = 0xFFB996;

inline lv_obj_t* rect(lv_obj_t* parent, int x, int y, int w, int h, uint32_t color)
{
    auto* obj = lv_obj_create(parent);
    lv_obj_remove_style_all(obj);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(obj, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_pos(obj, x, y);
    lv_obj_set_size(obj, w, h);
    lv_obj_set_style_bg_color(obj, lv_color_hex(color), 0);
    lv_obj_set_style_bg_opa(obj, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(obj, LV_RADIUS_CIRCLE, 0);
    return obj;
}

struct Avatar {
    lv_obj_t *root, *eyes[2], *arches[2], *mouth, *smile, *question;
    int lastFrame = -1;

    void create(lv_obj_t* panel)
    {
        lastFrame = -1;
        root = rect(panel, 7, 6, 47, 32, cream);
        lv_obj_set_style_bg_opa(root, LV_OPA_TRANSP, 0);
        rect(root, 21, 4, 2, 6, peach);
        rect(root, 19, 1, 6, 6, peach);
        rect(root, 4, 15, 36, 8, peach);
        rect(root, 7, 9, 30, 21, peach);
        for (int i = 0; i < 2; ++i) {
            eyes[i] = rect(root, 14 + 12*i, 16, 3, 6, ink);
            arches[i] = rect(root, 14 + 12*i, 16, 3, 2, ink);
            rect(root, 10 + 20*i, 22, 4, 2, 0xFF8785);
        }
        mouth = rect(root, 20, 22, 4, 2, ink);
        smile = rect(root, 18, 20, 8, 3, peach);
        question = lv_label_create(root);
        lv_obj_set_pos(question, 37, 0);
        lv_obj_set_style_text_font(question, &lv_font_montserrat_16, 0);
        lv_obj_set_style_text_color(question, lv_color_hex(0x9D4C0E), 0);
        lv_label_set_text(question, "?");
        animate(0, Gesture::Idle, 0, false);
    }

    void animate(uint32_t now, Gesture gesture, uint32_t elapsed, bool waiting)
    {
        bool happy = gesture == Gesture::Nod;
        bool curious = !happy && (waiting || gesture == Gesture::Glance);
        bool blink = !happy && now % 3800 >= 3660;
        // Two diminishing hops for a completion, a sideways look for input.
        int lift = 0;
        if (happy && elapsed < 800) {
            int step = (elapsed % 400) / 40;
            lift = (step <= 5 ? step : 10 - step) / (elapsed < 400 ? 1 : 2);
        }
        int shift = curious ? (elapsed < 700 ? 3 : 1) : 0;
        int frame = lift + 10*shift + 50*blink + 100*happy;
        if (frame == lastFrame) return;
        lastFrame = frame;
        lv_obj_set_pos(root, 7 + shift, 6 - lift);
        for (int i = 0; i < 2; ++i) {
            if (happy) lv_obj_remove_flag(arches[i], LV_OBJ_FLAG_HIDDEN);
            else lv_obj_add_flag(arches[i], LV_OBJ_FLAG_HIDDEN);
            lv_obj_set_pos(eyes[i], 14 + 12*i + shift - int(happy), happy || blink ? 18 : 16);
            lv_obj_set_size(eyes[i], happy || blink ? 5 : 3, happy || blink ? 2 : 6);
        }
        if (curious) lv_obj_add_flag(smile, LV_OBJ_FLAG_HIDDEN);
        else lv_obj_remove_flag(smile, LV_OBJ_FLAG_HIDDEN);
        lv_obj_set_pos(mouth, happy ? 18 : curious ? 20 : 19, happy ? 20 : 21);
        lv_obj_set_size(mouth, happy ? 8 : curious ? 4 : 6, happy ? 7 : 4);
        if (curious) lv_obj_remove_flag(question, LV_OBJ_FLAG_HIDDEN);
        else lv_obj_add_flag(question, LV_OBJ_FLAG_HIDDEN);
    }
};

struct ActivityBar {
    lv_obj_t* segments[30];
    int previousTotal = -1, previousWorking = -1;

    void create(lv_obj_t* panel)
    {
        previousTotal = previousWorking = -1;
        for (auto& segment : segments) {
            segment = rect(panel, 0, 15, 6, 12, 0xE8E1D6);
            lv_obj_add_flag(segment, LV_OBJ_FLAG_HIDDEN);
        }
    }

    void update(int total, int working)
    {
        if (previousTotal == total && previousWorking == working) return;
        previousTotal = total;
        previousWorking = working;
        for (int i = 0; i < 30; ++i) {
            auto* segment = segments[i];
            if (i >= total) {
                lv_obj_add_flag(segment, LV_OBJ_FLAG_HIDDEN);
                continue;
            }
            int pitch = total <= 15 ? 9 : 150 / total;
            lv_obj_set_x(segment, 307 - (total-i)*pitch);
            lv_obj_set_width(segment, pitch - (pitch < 7 ? 2 : 3));
            lv_obj_set_style_bg_color(segment, lv_color_hex(i < working ? 0x34977B : 0xE8E1D6), 0);
            lv_obj_remove_flag(segment, LV_OBJ_FLAG_HIDDEN);
        }
    }
};
}
