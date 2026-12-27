#pragma once
#include <ArduinoJson.hpp>
#include <cstdint>
#include <string>

namespace codex {
struct Snapshot {
    std::string names[30], states[30], done;
    int working = 0, total = 0;
    uint64_t sequence = 0, askSequence = 0;
    int waitingIndex = -1;

    bool parse(const char* bytes, size_t length, const char* code)
    {
        ArduinoJson::JsonDocument doc;
        if (ArduinoJson::deserializeJson(doc, bytes, length, ArduinoJson::DeserializationOption::NestingLimit(4)) ||
            doc["code"] != code || !doc["rows"].is<ArduinoJson::JsonArray>() ||
            !doc["seq"].is<uint64_t>() || !doc["done"].is<const char*>()) return false;
        total = doc["total"] | -1;
        working = doc["working"] | -1;
        if (total < 0 || total > 30 || working < 0 || working > total) return false;
        sequence = doc["seq"].as<uint64_t>();
        askSequence = doc["ask_seq"].as<uint64_t>();
        waitingIndex = -1;
        done = doc["done"].as<const char*>();
        int count = 0;
        for (auto row : doc["rows"].as<ArduinoJson::JsonArray>()) {
            if (count >= total || !row[0].is<const char*>() || !row[1].is<const char*>()) return false;
            names[count] = row[0].as<const char*>();
            states[count] = row[1].as<const char*>();
            if (waitingIndex < 0 && states[count] == "Needs you") waitingIndex = count;
            ++count;
        }
        return count == total;
    }
};
}
