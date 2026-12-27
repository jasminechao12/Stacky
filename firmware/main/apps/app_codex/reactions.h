#pragma once
#include <cstdint>

namespace codex {
enum class Gesture { Idle, Glance, Nod };

// Keep at most one of each movement queued. Never interrupt a return to center.
struct Reactions {
    uint64_t lastAsk = 0, lastDone = 0;
    bool pendingAsk = false, pendingDone = false, returning = false;
    Gesture active = Gesture::Idle;
    uint32_t started = 0;

    void observe(uint64_t ask, bool waiting, uint64_t done, bool completed)
    {
        if (ask > lastAsk) {
            lastAsk = ask;
            pendingAsk = waiting;
        }
        if (!waiting) pendingAsk = false;
        if (done > lastDone) {
            lastDone = done;
            pendingDone = completed;
        }
    }

    Gesture start(uint32_t now)
    {
        if (active != Gesture::Idle && now - started >= 1800 && returning) active = Gesture::Idle;
        if (active != Gesture::Idle || (!pendingAsk && !pendingDone)) return Gesture::Idle;
        if (pendingAsk) {
            pendingAsk = false;
            active = Gesture::Glance;
        } else {
            pendingDone = false;
            active = Gesture::Nod;
        }
        started = now;
        returning = false;
        return active;
    }

    bool shouldReturn(uint32_t now) const
    {
        return active != Gesture::Idle && !returning &&
               now - started >= (active == Gesture::Glance ? 700u : 450u);
    }
};
}
