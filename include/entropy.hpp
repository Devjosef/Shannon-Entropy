#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <vector>

namespace entropy {

// Base-2 Shannon entropy in bits over discrete action states (0=HOLD, 1=BUY, 2=SELL).
inline double shannon_entropy(const std::vector<int>& actions) {
    if (actions.empty()) return 0.0;

    std::array<std::size_t, 3> counts{0, 0, 0};
    std::vector<int> extra_vals;
    std::vector<std::size_t> extra_counts;

    for (int a : actions) {
        if (a >= 0 && a < 3) {
            ++counts[static_cast<std::size_t>(a)];
        } else {
            bool found = false;
            for (std::size_t i = 0; i < extra_vals.size(); ++i) {
                if (extra_vals[i] == a) {
                    ++extra_counts[i];
                    found = true;
                    break;
                }
            }
            if (!found) {
                extra_vals.push_back(a);
                extra_counts.push_back(1);
            }
        }
    }

    const double total = static_cast<double>(actions.size());
    double h = 0.0;

    for (std::size_t c : counts) {
        if (c > 0) {
            const double p = static_cast<double>(c) / total;
            h -= p * std::log2(p);
        }
    }
    for (std::size_t c : extra_counts) {
        if (c > 0) {
            const double p = static_cast<double>(c) / total;
            h -= p * std::log2(p);
        }
    }
    return h;
}

// Base-2 Shannon entropy of a non-negative (possibly unnormalized) weight vector.
inline double shannon_entropy_from_probabilities(const std::vector<double>& probabilities) {
    double sum = 0.0;
    for (double p : probabilities) {
        if (std::isfinite(p) && p > 0.0) {
            sum += p;
        }
    }
    if (!(sum > 0.0) || !std::isfinite(sum)) return 0.0;

    double h = 0.0;
    for (double p : probabilities) {
        if (!std::isfinite(p) || p <= 0.0) continue;
        const double q = p / sum;
        if (q > 0.0) {
            h -= q * std::log2(q);
        }
    }
    return h;
}

}  // namespace entropy
