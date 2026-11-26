#include <nlohmann/json.hpp>
#include <algorithm>
#include <cctype>
#include <chrono>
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

static std::string clean_symbol(const std::string& s) {
    std::string out;
    for (unsigned char ch : s)
        if (std::isalnum(ch)) out += static_cast<char>(std::tolower(ch));
    return out;
}

static std::vector<std::string> split_csv(const std::string& line) {
    std::vector<std::string> out;
    std::stringstream ss(line);
    std::string cell;
    while (std::getline(ss, cell, ',')) out.push_back(cell);
    return out;
}

// Price (column index 2) of the last data row, if the file has one.
static bool last_price(const std::string& path, double& price) {
    std::ifstream in(path);
    if (!in) return false;
    std::string line, last;
    while (std::getline(in, line))
        if (!line.empty() && line.rfind("PollTime", 0) != 0) last = line;
    if (last.empty()) return false;
    auto cells = split_csv(last);
    if (cells.size() < 3) return false;
    try { price = std::stod(cells[2]); } catch (...) { return false; }
    return true;
}

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: accumulator '<json>' <SYMBOL>\n";
        return 1;
    }

    std::string sym = clean_symbol(argv[2]);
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

    double price = j.value("c", 0.0);
    long long quote_time = j.value("t", 0LL);
    if (price <= 0.0) {  // Finnhub returns zeros for unknown symbols / no data
        std::cerr << "No valid price in response\n";
        return 1;
    }

    fs::create_directories("tests");
    const std::string path = "tests/" + sym + "_live_data.csv";
    const bool exists = fs::exists(path);

    std::string action;  // empty on first row
    double prev = 0.0;
    if (exists && last_price(path, prev)) {
        if (price > prev)      action = "1";
        else if (price < prev) action = "2";
        else                   action = "0";
    }

    std::ofstream csv(path, std::ios::app);
    if (!csv) {
        std::cerr << "Cannot open " << path << "\n";
        return 1;
    }
    if (!exists) csv << "PollTime,QuoteTime,Price,High,Low,Open,PrevClose,Action\n";

    auto tt = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
    std::tm tm_buf{};
    localtime_r(&tt, &tm_buf);

    csv << std::put_time(&tm_buf, "%Y-%m-%d %H:%M:%S") << ","
        << quote_time << ","
        << price << ","
        << j.value("h", 0.0) << ","
        << j.value("l", 0.0) << ","
        << j.value("o", 0.0) << ","
        << j.value("pc", 0.0) << ","
        << action << "\n";

    std::cout << "Data saved to " << path << std::endl;
    return 0;
}