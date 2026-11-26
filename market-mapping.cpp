#include <iostream>
#include <vector>
#include "entropy.hpp"

int main() {
    const std::vector<std::vector<int>> windows = {
        {0, 0, 1, 2, 2, 0, 1},  // mixed
        {0, 0, 0, 0, 0, 0, 0},  // all hold (predictable)
        {0, 1, 2, 0, 1, 2, 0},  // near uniform (counts 3/2/2, NOT the 1.585 maximum)
        {0, 1, 2, 0, 1, 2},     // exactly uniform: log2(3) = 1.585
    };
    const std::vector<double> market_vol = {2.5, 0.2, 3.0, 3.0};

    for (size_t i = 0; i < windows.size(); ++i) {
        std::cout << "Window " << i + 1
                  << " - Entropy: " << shannon_entropy(windows[i])
                  << ", Market Volatility: " << market_vol[i] << "\n";
    }
    return 0;
}