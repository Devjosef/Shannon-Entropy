#include <cmath>
#include <iomanip>
#include <iostream>
#include <vector>

#include "entropy.hpp"

int main() {
    const std::vector<std::vector<int>> windows = {
        {0, 0, 1, 2, 2, 0, 1},  // 3/2/2 -> ~1.55666 bits
        {0, 0, 0, 0, 0, 0, 0},  // all HOLD -> 0.00000 bits
        {0, 1, 2, 0, 1, 2, 0},  // 3/2/2 -> ~1.55666 bits
        {0, 1, 2, 0, 1, 2},     // uniform 2/2/2 -> log2(3) = 1.58496 bits
    };
    const std::vector<double> market_vol = {2.5, 0.2, 3.0, 3.0};
    const std::vector<double> expected = {1.5566567074628228, 0.0, 1.5566567074628228, 1.5849625007211563};

    std::cout << std::fixed << std::setprecision(5);
    for (std::size_t i = 0; i < windows.size(); ++i) {
        const double h = entropy::shannon_entropy(windows[i]);
        std::cout << "Window " << (i + 1)
                  << " - Entropy: " << h
                  << " bits, Market Volatility: " << market_vol[i] << "\n";
        if (std::fabs(h - expected[i]) > 1e-9) {
            std::cerr << "Mismatch on window " << (i + 1) << "\n";
            return 1;
        }
    }
    return 0;
}
