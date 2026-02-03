#include <iostream>
#include <fstream>
#include <vector>
#include <string>
#include <cstring>
#include <filesystem>
#include <curl/curl.h>
#include <chrono>
#include <atomic>
#include <mutex>

namespace fs = std::filesystem;

// Global Stats
std::atomic<int> success_count(0);
std::atomic<int> fail_count(0);

struct Job {
    std::string photo_id;
    std::string extension;
};

// Callback to write data to file
size_t write_data(void* ptr, size_t size, size_t nmemb, FILE* stream) {
    size_t written = fwrite(ptr, size, nmemb, stream);
    return written;
}

int main(int argc, char* argv[]) {
    if (argc < 4) {
        std::cerr << "Usage: cpp_bench <csv_file> <out_dir> <concurrency>" << std::endl;
        return 1;
    }

    std::string csv_path = argv[1];
    std::string out_dir = argv[2];
    int max_concurrency = std::stoi(argv[3]);
    int limit = (argc > 4) ? std::stoi(argv[4]) : 10000;

    // Create output directory
    fs::create_directories(out_dir);

    // Read CSV
    std::vector<Job> jobs;
    std::ifstream file(csv_path);
    std::string line;
    while (std::getline(file, line) && jobs.size() < limit) {
        size_t comma = line.find(',');
        if (comma != std::string::npos) {
            Job j;
            j.photo_id = line.substr(0, comma);
            j.extension = line.substr(comma + 1);
            // Trim extension if needed (simple hack)
            if (!j.extension.empty() && j.extension.back() == '\r') j.extension.pop_back();
            jobs.push_back(j);
        }
    }

    std::cout << "Starting C++ Benchmark with " << max_concurrency << " workers..." << std::endl;
    auto start_time = std::chrono::high_resolution_clock::now();

    curl_global_init(CURL_GLOBAL_ALL);
    CURLM* multi_handle = curl_multi_init();
    
    // Limits
    curl_multi_setopt(multi_handle, CURLMOPT_MAX_TOTAL_CONNECTIONS, max_concurrency);
    curl_multi_setopt(multi_handle, CURLMOPT_MAX_HOST_CONNECTIONS, max_concurrency);

    int running_handles = 0;
    size_t job_idx = 0;
    int active_transfers = 0;

    // Helper to add transfer
    auto add_transfer = [&](const Job& job) {
        CURL* eh = curl_easy_init();
        std::string url = "https://inaturalist-open-data.s3.amazonaws.com/photos/" + job.photo_id + "/medium." + job.extension;
        std::string path = out_dir + "/" + job.photo_id + "." + job.extension;

        // Check exists
        if (fs::exists(path)) return false; 

        FILE* fp = fopen(path.c_str(), "wb");
        if (!fp) return false;

        curl_easy_setopt(eh, CURLOPT_URL, url.c_str());
        curl_easy_setopt(eh, CURLOPT_WRITEFUNCTION, write_data);
        curl_easy_setopt(eh, CURLOPT_WRITEDATA, fp);
        curl_easy_setopt(eh, CURLOPT_PRIVATE, fp); // Store FP to close later
        curl_easy_setopt(eh, CURLOPT_TIMEOUT, 30L);
        curl_easy_setopt(eh, CURLOPT_FOLLOWLOCATION, 1L);
        curl_easy_setopt(eh, CURLOPT_SSL_VERIFYPEER, 0L); // Speedup
        curl_easy_setopt(eh, CURLOPT_SSL_VERIFYHOST, 0L);

        curl_multi_add_handle(multi_handle, eh);
        active_transfers++;
        return true;
    };

    // Fill initial queue
    while (active_transfers < max_concurrency && job_idx < jobs.size()) {
        if (!add_transfer(jobs[job_idx])) {
             // Skipped file or error opening, consider success or ignore?
             // Simple bench: treat as skipped
        }
        job_idx++;
    }

    // Event Loop
    do {
        int mc = curl_multi_perform(multi_handle, &running_handles);

        if (running_handles < active_transfers) {
             // Something finished
             CURLMsg* msg;
             int msgs_left;
             while ((msg = curl_multi_info_read(multi_handle, &msgs_left))) {
                 if (msg->msg == CURLMSG_DONE) {
                     CURL* eh = msg->easy_handle;
                     long response_code;
                     curl_easy_getinfo(eh, CURLINFO_RESPONSE_CODE, &response_code);
                     
                     FILE* fp = nullptr;
                     curl_easy_getinfo(eh, CURLINFO_PRIVATE, &fp);
                     if (fp) fclose(fp);

                     if (msg->data.result == CURLE_OK && response_code == 200) {
                         success_count++;
                     } else {
                         fail_count++;
                     }

                     curl_multi_remove_handle(multi_handle, eh);
                     curl_easy_cleanup(eh);
                     active_transfers--;
                 }
             }

             // Refill
             while (active_transfers < max_concurrency && job_idx < jobs.size()) {
                add_transfer(jobs[job_idx++]);
             }
        }
        
        if (running_handles > 0) {
            int numfds;
            curl_multi_wait(multi_handle, NULL, 0, 10, &numfds);
        }

    } while (running_handles > 0 || job_idx < jobs.size());

    curl_multi_cleanup(multi_handle);
    curl_global_cleanup();

    auto end_time = std::chrono::high_resolution_clock::now();
    std::chrono::duration<double> diff = end_time - start_time;
    double duration = diff.count();
    double rate = success_count / duration;

    std::cout << "\n=== C++ RESULTS ===" << std::endl;
    std::cout << "Time: " << duration << "s" << std::endl;
    std::cout << "Downloaded: " << success_count << std::endl;
    std::cout << "Failed: " << fail_count << std::endl;
    std::cout << "Rate: " << rate << " img/s" << std::endl;

    return 0;
}
