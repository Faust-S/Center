// Diagnostic executable only. Use the pinned original llama.cpp model,
// common sampler and chat template. No product runtime or second engine.
#include "llama.h"
#include "common.h"
#include "chat.h"
#include "sampling.h"
#include "ggml-backend.h"
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

static std::string read(const char *path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw std::runtime_error("input");
    return std::string(std::istreambuf_iterator<char>(file), {});
}

static void prefill(llama_context *ctx, common_batch &batch,
                    const llama_tokens &tokens, llama_pos &pos, bool last) {
    if (tokens.empty()) throw std::runtime_error("empty tokens");
    for (size_t i = 0; i < tokens.size(); i += 512) {
        batch.clear();
        const size_t n = std::min<size_t>(512, tokens.size() - i);
        for (size_t j = 0; j < n; ++j) {
            batch.add(tokens[i+j], pos + (llama_pos)j, 0, last && i+j+1 == tokens.size());
        }
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch.get()) != 0)
            throw std::runtime_error("prefill");
        pos += (llama_pos)n;
    }
}

static void probe(char **argv) {
    // Match ai_chat.cpp's context, incremental system/user formatting and
    // sampler. Fixed seed and optional grammar are experimental variables.
    using clock = std::chrono::steady_clock;
    const auto start = clock::now();
    auto ms = [](clock::duration value) {
        return std::chrono::duration_cast<std::chrono::milliseconds>(value).count();
    };
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    std::unique_ptr<llama_model, decltype(&llama_model_free)> model(
        llama_model_load_from_file(argv[1], mp), llama_model_free);
    if (!model) throw std::runtime_error("model");
    auto cp = llama_context_default_params();
    cp.n_ctx = 8192; cp.n_batch = 512; cp.n_ubatch = 512;
    cp.n_threads = 2; cp.n_threads_batch = 2;
    std::unique_ptr<llama_context, decltype(&llama_free)> ctx(
        llama_init_from_model(model.get(), cp), llama_free);
    if (!ctx) throw std::runtime_error("context");
    const auto loaded = clock::now();
    auto templates = common_chat_templates_init(model.get(), "");
    if (!common_chat_templates_was_explicit(templates.get())) throw std::runtime_error("template");
    common_chat_msg system, user;
    system.role = "system"; system.content = read(argv[2]);
    user.role = "user"; user.content = read(argv[3]);
    std::vector<common_chat_msg> history;
    auto sys = common_chat_format_single(templates.get(), history, system, false, false);
    history.push_back(system);
    auto prompt = common_chat_format_single(templates.get(), history, user, true, false);
    const auto opening = prompt.rfind("<think>");
    const auto closing = prompt.rfind("</think>");
    std::cout << "IWXA_TEMPLATE_THINK_PREFILL="
              << ((opening != std::string::npos && (closing == std::string::npos || opening > closing)) ? 1 : 0)
              << std::endl;
    auto sys_tokens = common_tokenize(ctx.get(), sys, true, true);
    auto user_tokens = common_tokenize(ctx.get(), prompt, true, true);
    if (sys_tokens.size() + user_tokens.size() + 512 + 4 > llama_n_ctx(ctx.get()))
        throw std::runtime_error("capacity");
    common_params_sampling sampling;
    sampling.temp = 0.3f;
    sampling.seed = (uint32_t)std::stoul(argv[5]);
    if (std::string(argv[6]) != "-")
        sampling.grammar = {COMMON_GRAMMAR_TYPE_USER, read(argv[6])};
    std::unique_ptr<common_sampler, decltype(&common_sampler_free)> sampler(
        common_sampler_init(model.get(), sampling), common_sampler_free);
    if (!sampler || common_sampler_get_seed(sampler.get()) != sampling.seed)
        throw std::runtime_error("seed");
    common_batch batch(ctx.get());
    llama_pos pos = 0;
    prefill(ctx.get(), batch, sys_tokens, pos, false);
    prefill(ctx.get(), batch, user_tokens, pos, true);
    std::ofstream out(argv[4], std::ios::binary | std::ios::trunc);
    if (!out) throw std::runtime_error("output");
    const auto *vocab = llama_model_get_vocab(model.get());
    const auto prefilled = clock::now();
    auto timing = [&]() {
        std::cout << "IWXA_PROBE_TIMING=" << ms(loaded-start) << ":"
                  << ms(prefilled-loaded) << ":" << ms(clock::now()-prefilled) << std::endl;
    };
    for (int n = 1; n <= 512; ++n) {
        auto id = common_sampler_sample(sampler.get(), ctx.get(), -1);
        common_sampler_accept(sampler.get(), id, true);
        batch.clear(); batch.add(id, pos++, 0, true);
        if (llama_process(ctx.get(), LLAMA_PROCESS_TYPE_DECODE, batch.get()) != 0)
            throw std::runtime_error("decode");
        if (llama_vocab_is_eog(vocab, id)) {
            out.close();
            if (!out) throw std::runtime_error("write");
            timing();
            std::cout << "IWXA_PROBE=EOG:" << n << std::endl;
            return;
        }
        auto piece = common_token_to_piece(ctx.get(), id);
        out.write(piece.data(), piece.size());
        if (!out) throw std::runtime_error("write");
    }
    out.close();
    if (!out) throw std::runtime_error("write");
    timing();
    std::cout << "IWXA_PROBE=LIMIT:512" << std::endl;
}

int main(int argc, char **argv) {
    if (argc != 7) return 2;
    try {
        ggml_backend_load_all(); llama_backend_init();
        probe(argv);
        llama_backend_free();
        return 0;
    } catch (...) {
        // Captured by runner, never print prompt, output or private paths.
        std::cerr << "IWXA_PROBE_FAILURE" << std::endl;
        return 1;
    }
}
