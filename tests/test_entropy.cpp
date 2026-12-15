#include <cassert>
#include <cmath>
#include <vector>
#include "entropy.hpp"

namespace {

bool approx_equal(double a, double b, double tol = 1e-6) {
    return std::fabs(a - b) <= tol;
}

}  // namespace

int main() {
    // Empty sequence -> 0.0 bits
    std::vector<int> empty_actions;
    assert(approx_equal(entropy::shannon_entropy(empty_actions), 0.0));

    // Only one state (e.g., HOLD = 0) -> 0.0 bits
    std::vector<int> all_hold = {0, 0, 0, 0, 0};
    assert(approx_equal(entropy::shannon_entropy(all_hold), 0.0));

    // Even distribution over 3 states -> log2(3) ≈ 1.5849625 bits
    std::vector<int> uniform_three = {0, 1, 2, 0, 1, 2};
    assert(approx_equal(entropy::shannon_entropy(uniform_three), std::log2(3.0)));

    // 3/2/2 distribution -> 1.556657 bits
    std::vector<int> mixed_seven = {0, 0, 1, 2, 2, 0, 1};
    assert(approx_equal(entropy::shannon_entropy(mixed_seven), 1.5566567074628228));

    // Probability vector directly -> even distribution (1/3, 1/3, 1/3)
    std::vector<double> probs = {1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0};
    assert(approx_equal(entropy::shannon_entropy_from_probabilities(probs), std::log2(3.0)));

    // Deterministic probability -> 0.0 bits
    std::vector<double> cert_prob = {1.0, 0.0, 0.0};
    assert(approx_equal(entropy::shannon_entropy_from_probabilities(cert_prob), 0.0));

    return 0;
}
