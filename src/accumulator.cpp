#include <nlohmann/json.hpp>
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdlib>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;
using json = nlohmann::json;

namespace {

std::string clean_symbol(const std::string& s) {
    std::string out;
    out.reserve(s.size());
    for (unsigned char ch : s) {
        if (std::isalnum(ch)) {
            out += static_cast<char>(std::tolower(ch));
        }
    }
    return out;
}

std::vector<std::string> split_csv(const std::string& line) {
    std::vector<std::string> out;
    std::stringstream ss(line);
    std::string cell;
    while (std::getline(ss, cell, ',')) {
        out.push_back(cell);
    }
    return out;
}

bool parse_price(const json& j, double& out) {
    if (!j.contains("price")) return false;
    try {
        if (j["price"].is_number()) {
            out = j["price"].get<double>();
            return true;
        }
        if (j["price"].is_string()) {
            const std::string s = j["price"].get<std::string>();
            char* end_ptr = nullptr;
            const double val = std::strtod(s.c_str(), &end_ptr);
            if (end_ptr != s.c_str() && *end_ptr == '\0') {
                out = val;
                return true;
            }
        }
    } catch (...) {
        return false;
    }
    return false;
}

bool last_price(const std::string& path, double& prev_price) {
    std::ifstream in(path);
    if (!in) return false;
    std::string line, last;
    while (std::getline(in, line)) {
        if (!line.empty() && line.rfind("PollTimeUtc,", 0) != 0) {
            last = line;
        }
    }
    if (last.empty()) return false;
    const auto cells = split_csv(last);
    if (cells.size() < 3) return false;
    try {
        prev_price = std::stod(cells[2]);
    } catch (...) {
        return false;
    }
    return true;
}

std::string utc_now_iso() {
    const auto now = std::chrono::system_clock::now();
    const auto tt = std::chrono::system_clock::to_time_t(now);
    std::tm tm_utc{};
#if defined(_WIN32)
    gmtime_s(&tm_utc, &tt);
#else
    gmtime_r(&tt, &tm_utc);
#endif
    std::ostringstream oss;
    oss << std::put_time(&tm_utc, "%Y-%m-%dT%H:%M:%SZ");
    return oss.str();
}

long long unix_now_sec() {
    const auto now = std::chrono::system_clock::now();
    return static_cast<long long>(
        std::chrono::duration_cast<std::chrono::seconds>(now.time_since_epoch()).count());
}

}  // namespace

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: accumulator '<json>' <SYMBOL>\n";
        return 1;
    }

    const std::string sym = clean_symbol(argv[2]);
    if (sym.empty()) {
        std::cerr << "Invalid symbol\n";
        return 1;
    }

    json j;
    try {
        j = json::parse(argv[1]);
    } catch (...) {
        std::cerr << "Invalid JSON\n";
        return 1;
    }
    if (!j.is_object()) {
        std::cerr << "JSON root must be an object\n";
        return 1;
    }

    double price = 0.0;
    if (!parse_price(j, price) || price <= 0.0) {
        std::cerr << "No valid price in response\n";
        return 1;
    }

    const long long quote_time = unix_now_sec();

    std::error_code ec;
    fs::create_directories("data/raw", ec);
    const std::string path = "data/raw/" + sym + "_live_data.csv";
    const bool exists = fs::exists(path, ec);

    double prev = 0.0;
    const bool has_prev = exists && last_price(path, prev);

    std::string action;
    if (has_prev) {
        if (price > prev) {
            action = "1";
        } else if (price < prev) {
            action = "2";
        } else {
            action = "0";
        }
    }

    std::ofstream csv(path, std::ios::app);
    if (!csv) {
        std::cerr << "Cannot open " << path << "\n";
        return 1;
    }
    if (!exists) {
        csv << "PollTimeUtc,QuoteTime,Price,Action\n";
    }

    csv << utc_now_iso() << ","
        << quote_time << ","
        << std::setprecision(10) << price << ","
        << action << "\n";

    std::cout << "Data saved to " << path << "\n";
    return 0;
}
