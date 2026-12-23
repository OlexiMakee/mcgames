/* Loaded into every Windows program by the engine's start program (gamedeck/engine_sound.py).

Apple's sound library keeps a record at the start of its 10 MB pool and gives the free rest back to macOS with
MADV_FREE. An Intel program counts in pages of 4 KB, the processor in 16 KB, so the record and the first free pages can
share one real page. When memory runs short, macOS drops that page with the record in it, and the next use of the sound
device ends the program. Here the pages at both ends are not given back. */

#include <stddef.h>
#include <sys/mman.h>

#define PAGE 0x4000

static int give_back(void *start, size_t size, int advice) {
  if (advice == MADV_FREE) {
    if (size <= 2 * PAGE) return 0;
    start = (char *)start + PAGE;
    size -= 2 * PAGE;
  }
  return madvise(start, size, advice);
}

__attribute__((used, section("__DATA,__interpose"))) static struct {
  const void *ours, *theirs;
} guard = {(const void *)give_back, (const void *)madvise};
