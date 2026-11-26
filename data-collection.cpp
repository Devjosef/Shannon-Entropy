#pragma once
#include <cmath>
#include <map>
#include <vector>

// Entropy in bits of the empirical distribution of a vector of actions.
inline double shannon_entropy(const std::vector<int>& actions) {
    if (actions.empty()) return 0.0;
    std::map<int, int> counts;
    for (int a : actions) counts[a]++;
    const double total = static_cast<double>(actions.size());
    double entropy = 0.0;
    for (const auto& kv : counts) {
        double p = kv.second / total;
        if (p > 0) entropy -= p * std::log2(p);
    }
    return entropy;
}

// Entropy of a (possibly unnormalized) probability vector; negatives ignored.
inline double shannon_entropy_from_probabilities(const std::vector<double>& probabilities) {
    double sum = 0.0;
    for (double p : probabilities)
        if (p > 0.0) sum += p;
    if (sum <= 0.0) return 0.0;

    double entropy = 0.0;
    for (double p : probabilities) {
        if (p <= 0.0) continue;
        double q = p / sum;
        entropy -= q * std::log2(q);
    }
    return entropy;
}