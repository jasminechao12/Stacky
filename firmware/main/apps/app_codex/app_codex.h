#pragma once
#include <mooncake.h>

class AppCodex : public mooncake::AppAbility {
public:
    static constexpr const char* launcherName = "Codex Monitor";
    AppCodex();
    void onOpen() override;
    void onRunning() override;
    void onClose() override;
};
