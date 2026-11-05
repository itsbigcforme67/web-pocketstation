// C++ twin of tests/com_read.mjs: dock, then talk to the BIOS like a PSX. Output must match the JS.
//   g++ -O2 -std=c++11 -I../src comtest.cpp ../src/pscore.cpp -o /tmp/.../comtest && ./comtest bios card [sector] [file]
#include "../src/pscore.h"
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
using namespace ps;
static PocketStation P;
static std::vector<uint8_t> load(const char* f) { std::vector<uint8_t> v; FILE* fp = fopen(f, "rb"); if (!fp) { perror(f); exit(1); }
  int c; while ((c = fgetc(fp)) != EOF) v.push_back(c); fclose(fp); return v; }
static std::vector<uint32_t> xfer(const std::vector<int>& bytes) {
  std::vector<uint32_t> out;
  for (size_t i = 0; i < bytes.size(); i++) { uint32_t r = P.comByte(bytes[i], i == 0); out.push_back(r); if (!(r & 0x100)) break; }
  P.comEnd(); P.runMs(2); return out;
}
static std::string hex(const std::vector<uint32_t>& a, size_t from, size_t to) {
  std::string s; char b[8];
  for (size_t i = from; i < to && i < a.size(); i++) { snprintf(b, 8, "%s%02x", (a[i] & 0x100) ? "" : "!", a[i] & 0xFF); if (!s.empty()) s += ' '; s += b; }
  return s;
}
static std::vector<int> pad(std::vector<int> v, int n) { v.insert(v.end(), n, 0); return v; }
int main(int argc, char** argv) {
  std::vector<uint8_t> bios = load(argv[1]), card = load(argv[2]);
  card.resize(0x20000, 0);
  int sector = argc > 3 ? atoi(argv[3]) : 0, file = argc > 4 ? atoi(argv[4]) : 0;
  P.init(bios.data(), card.data());
  DateTime d{2026, 11, 2, 13, 30, 0, 1};
  P.bootFile(file, d);
  P.runMs(2000);
  P.dock(true);
  for (int i = 0; i < 6; i++) { P.runMs(250); }
  auto rd = xfer(pad({0x81, 0x52, 0, 0, sector >> 8, sector & 255}, 140));
  printf("read %s ... %s len %zu\n", hex(rd, 0, 12).c_str(), hex(rd, rd.size() - 6, rd.size()).c_str(), rd.size());
  printf("id   %s\n", hex(xfer({0x81, 0x53, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}), 0, 99).c_str());
  printf("5a   %s\n", hex(xfer(pad({0x81, 0x5a}, 24)), 0, 99).c_str());
  printf("58   %s\n", hex(xfer(pad({0x81, 0x58}, 12)), 0, 99).c_str());
  std::vector<int> wr = {0x81, 0x57, 0, 0, 0x00, 0x3f}; int chk = 0x3f;
  for (int i = 0; i < 128; i++) { int v = (i * 7 + 3) & 255; wr.push_back(v); chk ^= v; }
  wr.push_back(chk); wr.push_back(0); wr.push_back(0); wr.push_back(0);
  auto w = xfer(wr);
  printf("write %s ... %s len %zu\n", hex(w, 0, 10).c_str(), hex(w, w.size() - 6, w.size()).c_str(), w.size());
  P.runMs(2);  // the C++ kernel is busy ~2 ms longer than the JS after a write (timing only, data matches)
  printf("read3f %s\n", hex(xfer(pad({0x81, 0x52, 0, 0, 0, 0x3f}, 140)), 8, 20).c_str());
  printf("flag now %s\n", hex(xfer({0x81, 0x52, 0, 0}), 0, 2).c_str());
}
