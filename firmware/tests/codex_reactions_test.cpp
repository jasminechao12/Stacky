#include "apps/app_codex/reactions.h"
#include <cassert>

using codex::Gesture;
using codex::Reactions;

int main()
{
    Reactions queue;
    queue.observe(1, true, 0, false);
    assert(queue.start(0) == Gesture::Glance);
    queue.observe(1, true, 1, true);
    assert(queue.start(500) == Gesture::Idle);
    assert(!queue.shouldReturn(699));
    assert(queue.shouldReturn(700));
    queue.returning = true;
    assert(queue.start(1799) == Gesture::Idle);
    assert(queue.start(1800) == Gesture::Nod);
    assert(queue.shouldReturn(2250));
    queue.returning = true;
    queue.observe(1, true, 1, true);
    assert(queue.start(3600) == Gesture::Idle);

    // Old completions, retransmissions and resolved prompts don't move the head.
    queue.observe(2, true, 2, false);
    queue.observe(2, false, 2, false);
    assert(queue.start(4000) == Gesture::Idle);
    queue.observe(3, true, 2, false);
    assert(queue.start(4100) == Gesture::Glance);
}
