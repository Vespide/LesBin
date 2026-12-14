// minihud layer: counts frames, keeps the FPS limit and copies the HUD picture into the swapchain image inside vkQueuePresentKHR.
// Commands go only to the queue the game presents on: Vulkan forbids other threads to use it during that call.
// MangoHud 0.6.9 breaks BeamNG exactly here: it submits to another queue that the game is using at that moment.
// Anything unexpected = the frame is presented without the HUD.
#define _GNU_SOURCE
#define VK_NO_PROTOTYPES
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "vulkan/vulkan_core.h"
#include "vulkan/vk_layer.h"
#include "shared.h"

#define EXPORT __attribute__((visibility("default")))
#define KEY(h) (*(void **)(h))
#define MAX_IMAGES 8

typedef struct Dev {
    struct Dev *next;
    void *key; VkDevice d; VkPhysicalDevice phys;
    PFN_vkGetInstanceProcAddr gipa; PFN_vkGetDeviceProcAddr gdpa; PFN_vkSetDeviceLoaderData set_loader;
    VkPhysicalDeviceMemoryProperties mem;
#define FNS(X) X(GetDeviceQueue) X(GetDeviceQueue2) X(QueuePresentKHR) X(QueueSubmit) X(CreateSwapchainKHR) X(DestroySwapchainKHR) X(DestroyDevice) \
    X(GetSwapchainImagesKHR) X(CreateBuffer) X(DestroyBuffer) X(GetBufferMemoryRequirements) X(AllocateMemory) X(FreeMemory) X(BindBufferMemory) X(MapMemory) \
    X(CreateCommandPool) X(DestroyCommandPool) X(AllocateCommandBuffers) X(BeginCommandBuffer) X(EndCommandBuffer) X(ResetCommandBuffer) \
    X(CmdPipelineBarrier) X(CmdCopyBufferToImage) X(CreateFence) X(DestroyFence) X(ResetFences) X(WaitForFences) X(CreateSemaphore) X(DestroySemaphore)
#define X(n) PFN_vk##n n;
    FNS(X)
#undef X
    uint32_t nsem; VkSemaphore sems[256]; // semaphores of destroyed swapchains: freed with the device, presents may still wait on them
} Dev;

typedef struct Queue { struct Queue *next; VkQueue q; uint32_t family; int usable; } Queue;

typedef struct Swap {
    struct Swap *next;
    Dev *dev; VkSwapchainKHR sc; VkFormat format; VkExtent2D extent; uint32_t n;
    VkImage img[MAX_IMAGES];
    VkCommandPool pool; uint32_t pool_family; int broken;
    VkCommandBuffer cmd[MAX_IMAGES]; VkFence fence[MAX_IMAGES]; VkSemaphore sem[MAX_IMAGES]; int busy[MAX_IMAGES];
    uint32_t drawn[MAX_IMAGES]; // version of the HUD picture recorded in the command buffer, 0 = none
    VkBuffer buf; VkDeviceMemory bufmem; uint8_t *map;
    Frame pic, tmp; uint32_t version; VkBufferImageCopy rg[MAX_RECTS];
} Swap;

static struct Inst { void *key; VkInstance i; PFN_vkGetInstanceProcAddr gipa; } insts[64];
static Dev *devs; static Queue *queues; static Swap *swaps;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static Shared *shm;
static int global, tried; // global: loaded as the implicit layer of "minihud-global", not by the minihud command
extern char **environ;

__attribute__((constructor)) static void init(void) {
    const char *path = getenv("MINIHUD_SHM");
    global = !path;
    int fd = path ? open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW) : -1;
    if (fd < 0) return;
    if (lseek(fd, 0, SEEK_END) >= (off_t)sizeof(Shared)) {
        void *p = mmap(NULL, sizeof(Shared), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (p != MAP_FAILED) shm = p;
    }
    close(fd);
}

static struct Inst inst_of(void *key) {
    struct Inst r = {0};
    pthread_mutex_lock(&lock);
    for (int i = 0; i < 64 && insts[i].key; i++) if (insts[i].key == key) { r = insts[i]; break; }
    pthread_mutex_unlock(&lock);
    return r;
}
#define FIND(type, list, cond) ({ pthread_mutex_lock(&lock); type *p = list; while (p && !(cond)) p = p->next; pthread_mutex_unlock(&lock); p; })
static Dev *dev_of(void *h) { void *k = KEY(h); return FIND(Dev, devs, p->key == k); }
static void unlink_dev(Dev *d) { for (Dev **p = &devs; *p; p = &(*p)->next) if (*p == d) { *p = d->next; break; } }

// minihud-global: the first swapchain of a program starts a minihud process for it ("minihud --attach PID FILE", next to this library)
static void start_helper(void) {
    const char *rt = getenv("XDG_RUNTIME_DIR");
    Dl_info di;
    if (!rt || !*rt || !dladdr((void *)start_helper, &di) || !di.dli_fname) return;
    char script[4096], file[4096], pid[16];
    const char *slash = strrchr(di.dli_fname, '/');
    if (!slash || snprintf(script, sizeof script, "%.*s/minihud", (int)(slash - di.dli_fname), di.dli_fname) >= (int)sizeof script) return;
    if (snprintf(file, sizeof file, "%s/minihud-g%d", rt, (int)getpid()) >= (int)sizeof file) return;
    snprintf(pid, sizeof pid, "%d", (int)getpid());
    int fd = open(file, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd < 0 && errno == EEXIST && unlink(file) == 0) fd = open(file, O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600); // left by an earlier process with this pid
    if (fd < 0) return;
    void *p = ftruncate(fd, sizeof(Shared)) == 0 ? mmap(NULL, sizeof(Shared), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0) : MAP_FAILED;
    close(fd);
    if (p == MAP_FAILED) { unlink(file); return; }
    size_t n = 0; while (environ[n]) n++;
    char **env = malloc((n + 2) * sizeof *env), *argv[] = {script, "--attach", pid, file, NULL};
    if (!env) { munmap(p, sizeof(Shared)); unlink(file); return; }
    memcpy(env, environ, n * sizeof *env); env[n] = "DISABLE_MINIHUD=1"; env[n + 1] = NULL; // the helper is no Vulkan program anyway
    pid_t c = fork(); // only async-signal-safe calls in the child: the game has threads
    if (c == 0) { setsid(); if (fork() == 0) execve(script, argv, env); _exit(0); } // forked twice: the game gets no child of its own
    if (c > 0) waitpid(c, NULL, 0);
    free(env);
    if (c < 0) { munmap(p, sizeof(Shared)); unlink(file); return; }
    shm = p;
}

// ---- the HUD picture ----

// Copy the picture from shared memory. It comes from another process, so nothing in it is trusted.
static void read_picture(Swap *s) {
    Frame *f = &s->tmp;
    uint32_t v = __atomic_load_n(&shm->version, __ATOMIC_ACQUIRE);
    if (v == 0 || (v & 1) || v == s->version) return;
    memcpy(f, &shm->frame, sizeof *f);
    __atomic_thread_fence(__ATOMIC_ACQUIRE);
    if (__atomic_load_n(&shm->version, __ATOMIC_RELAXED) != v) return; // written meanwhile: next frame
    if (f->w == 0 || f->h == 0 || f->w > MAX_W || f->h > MAX_H || f->n > MAX_RECTS || f->x > 16384 || f->y > 16384) return;
    for (uint32_t i = 0; i < f->n; i++) {
        const Rect *r = &f->rect[i];
        if (!r->w || !r->h || (uint32_t)r->x + r->w > f->w || (uint32_t)r->y + r->h > f->h) return;
    }
    s->pic = *f;
    s->version = v;
}

static int swap_format(VkFormat f) { // 1 = BGRA, 2 = RGBA, 0 = no HUD. shortcut: 8 bit only, add 10 bit and HDR when a game uses them
    switch (f) {
    case VK_FORMAT_B8G8R8A8_UNORM: case VK_FORMAT_B8G8R8A8_SRGB: return 1;
    case VK_FORMAT_R8G8B8A8_UNORM: case VK_FORMAT_R8G8B8A8_SRGB: return 2;
    default: return 0;
    }
}

static int record(Swap *s, uint32_t i) {
    Dev *d = s->dev;
    VkBufferImageCopy *rg = s->rg;
    uint8_t *out = s->map + (size_t)i * MAX_W * MAX_H * 4;
    int bgra = swap_format(s->format) == 1;
    for (uint32_t k = 0; k < s->pic.w * s->pic.h; k++) {
        uint32_t c = s->pic.pixel[k]; // 0xRRGGBB
        out[k * 4 + (bgra ? 2 : 0)] = c >> 16; out[k * 4 + 1] = c >> 8; out[k * 4 + (bgra ? 0 : 2)] = c; out[k * 4 + 3] = 255;
    }
    uint32_t n = 0;
    for (uint32_t k = 0; k < s->pic.n; k++) {
        const Rect *r = &s->pic.rect[k];
        uint32_t x = s->pic.x + r->x, y = s->pic.y + r->y;
        if (x + r->w > s->extent.width || y + r->h > s->extent.height) continue;
        rg[n++] = (VkBufferImageCopy){ .bufferOffset = ((VkDeviceSize)i * MAX_W * MAX_H + r->y * s->pic.w + r->x) * 4,
            .bufferRowLength = s->pic.w, .bufferImageHeight = 0,
            .imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .imageOffset = {x, y, 0}, .imageExtent = {r->w, r->h, 1} };
    }
    if (d->ResetCommandBuffer(s->cmd[i], 0) != VK_SUCCESS) return 0;
    VkCommandBufferBeginInfo bi = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, NULL, 0, NULL};
    if (d->BeginCommandBuffer(s->cmd[i], &bi) != VK_SUCCESS) return 0;
    VkImageMemoryBarrier b = { .sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, .srcAccessMask = 0, .dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
        .oldLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, .newLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,
        .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
        .image = s->img[i], .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1} };
    d->CmdPipelineBarrier(s->cmd[i], VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, NULL, 0, NULL, 1, &b);
    if (n) d->CmdCopyBufferToImage(s->cmd[i], s->buf, s->img[i], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, n, rg);
    b.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT; b.dstAccessMask = 0;
    b.oldLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL; b.newLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
    d->CmdPipelineBarrier(s->cmd[i], VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, 0, 0, NULL, 0, NULL, 1, &b);
    if (d->EndCommandBuffer(s->cmd[i]) != VK_SUCCESS) return 0;
    s->drawn[i] = s->version;
    return 1;
}

// ---- per swapchain objects ----

static int memory_type(Dev *d, uint32_t bits) {
    const VkMemoryPropertyFlags need = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    for (uint32_t i = 0; i < d->mem.memoryTypeCount; i++)
        if ((bits & 1u << i) && (d->mem.memoryTypes[i].propertyFlags & need) == need) return i;
    return -1;
}

// First present of a swapchain: make the command buffers for the family of the present queue. Failure = no HUD.
static int prepare(Swap *s, uint32_t family) {
    Dev *d = s->dev;
    VkCommandPoolCreateInfo pi = {VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, NULL, VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, family};
    if (d->CreateCommandPool(d->d, &pi, NULL, &s->pool) != VK_SUCCESS) return 0;
    s->pool_family = family;
    VkCommandBufferAllocateInfo ai = {VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, NULL, s->pool, VK_COMMAND_BUFFER_LEVEL_PRIMARY, s->n};
    if (d->AllocateCommandBuffers(d->d, &ai, s->cmd) != VK_SUCCESS) return 0;
    for (uint32_t i = 0; i < s->n; i++) {
        if (d->set_loader ? d->set_loader(d->d, s->cmd[i]) != VK_SUCCESS : 1) return 0;
        VkFenceCreateInfo fi = {VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, NULL, 0};
        VkSemaphoreCreateInfo si = {VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO, NULL, 0};
        if (d->CreateFence(d->d, &fi, NULL, &s->fence[i]) != VK_SUCCESS || d->CreateSemaphore(d->d, &si, NULL, &s->sem[i]) != VK_SUCCESS) return 0;
    }
    VkBufferCreateInfo bi = {VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, NULL, 0, (VkDeviceSize)MAX_W * MAX_H * 4 * s->n, VK_BUFFER_USAGE_TRANSFER_SRC_BIT, VK_SHARING_MODE_EXCLUSIVE, 0, NULL};
    if (d->CreateBuffer(d->d, &bi, NULL, &s->buf) != VK_SUCCESS) return 0;
    VkMemoryRequirements req; d->GetBufferMemoryRequirements(d->d, s->buf, &req);
    int type = memory_type(d, req.memoryTypeBits);
    if (type < 0) return 0;
    VkMemoryAllocateInfo mi = {VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, NULL, req.size, type};
    if (d->AllocateMemory(d->d, &mi, NULL, &s->bufmem) != VK_SUCCESS) return 0;
    if (d->BindBufferMemory(d->d, s->buf, s->bufmem, 0) != VK_SUCCESS) return 0;
    return d->MapMemory(d->d, s->bufmem, 0, VK_WHOLE_SIZE, 0, (void **)&s->map) == VK_SUCCESS;
}

static void free_swap(Swap *s) { // the caller has removed it from the list
    Dev *d = s->dev;
    for (uint32_t i = 0; i < s->n; i++) {
        if (s->busy[i]) d->WaitForFences(d->d, 1, &s->fence[i], VK_TRUE, 1000000000);
        if (s->fence[i]) d->DestroyFence(d->d, s->fence[i], NULL);
        if (s->sem[i] && d->nsem < 256) d->sems[d->nsem++] = s->sem[i]; // beyond 256 they are lost, not freed in use
    }
    if (s->buf) d->DestroyBuffer(d->d, s->buf, NULL);
    if (s->bufmem) d->FreeMemory(d->d, s->bufmem, NULL);
    if (s->pool) d->DestroyCommandPool(d->d, s->pool, NULL);
    free(s);
}

// ---- hooks ----

static VkResult VKAPI_CALL create_instance(const VkInstanceCreateInfo *ci, const VkAllocationCallbacks *a, VkInstance *out) {
    VkLayerInstanceCreateInfo *li = (void *)ci->pNext;
    while (li && !(li->sType == VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO && li->function == VK_LAYER_LINK_INFO)) li = (void *)li->pNext;
    if (!li) return VK_ERROR_INITIALIZATION_FAILED;
    PFN_vkGetInstanceProcAddr gipa = li->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    li->u.pLayerInfo = li->u.pLayerInfo->pNext;
    PFN_vkCreateInstance next = (PFN_vkCreateInstance)gipa(NULL, "vkCreateInstance");
    if (!next) return VK_ERROR_INITIALIZATION_FAILED;
    VkResult r = next(ci, a, out);
    if (r != VK_SUCCESS) return r;
    pthread_mutex_lock(&lock); // shortcut: 64 instances per process, hook vkDestroyInstance if a game needs more
    for (int i = 0; i < 64; i++) if (!insts[i].key || insts[i].key == KEY(*out)) { insts[i] = (struct Inst){KEY(*out), *out, gipa}; break; }
    pthread_mutex_unlock(&lock);
    return r;
}

static VkResult VKAPI_CALL create_device(VkPhysicalDevice phys, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) {
    VkLayerDeviceCreateInfo *li = (void *)ci->pNext, *cb = li;
    while (li && !(li->sType == VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO && li->function == VK_LAYER_LINK_INFO)) li = (void *)li->pNext;
    while (cb && !(cb->sType == VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO && cb->function == VK_LOADER_DATA_CALLBACK)) cb = (void *)cb->pNext;
    if (!li) return VK_ERROR_INITIALIZATION_FAILED;
    PFN_vkGetInstanceProcAddr gipa = li->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    PFN_vkGetDeviceProcAddr gdpa = li->u.pLayerInfo->pfnNextGetDeviceProcAddr;
    li->u.pLayerInfo = li->u.pLayerInfo->pNext;
    struct Inst in = inst_of(KEY(phys));
    PFN_vkCreateDevice next = (PFN_vkCreateDevice)gipa(in.i, "vkCreateDevice");
    if (!next) return VK_ERROR_INITIALIZATION_FAILED;
    VkResult r = next(phys, ci, a, out);
    if (r != VK_SUCCESS) return r;
    Dev *d = calloc(1, sizeof *d);
    if (!d) return r; // the game runs, only without the layer's hooks
    d->key = KEY(*out); d->d = *out; d->phys = phys; d->gipa = gipa; d->gdpa = gdpa;
    d->set_loader = cb ? cb->u.pfnSetDeviceLoaderData : NULL;
#define X(n) d->n = (PFN_vk##n)gdpa(*out, "vk" #n);
    FNS(X)
#undef X
    PFN_vkGetPhysicalDeviceMemoryProperties mp = (void *)gipa(in.i, "vkGetPhysicalDeviceMemoryProperties");
    if (mp) mp(phys, &d->mem);
    pthread_mutex_lock(&lock);
    for (Dev *p = devs; p; p = p->next) if (p->key == d->key) { unlink_dev(p); break; } // address reused by a new device
    d->next = devs; devs = d;
    pthread_mutex_unlock(&lock);
    return r;
}

static void VKAPI_CALL destroy_device(VkDevice dev, const VkAllocationCallbacks *a) {
    if (!dev) return;
    Dev *d = dev_of(dev);
    if (!d) return;
    for (;;) { // swapchains the game did not destroy
        pthread_mutex_lock(&lock);
        Swap **p = &swaps; while (*p && (*p)->dev != d) p = &(*p)->next;
        Swap *s = *p; if (s) *p = s->next;
        pthread_mutex_unlock(&lock);
        if (!s) break;
        free_swap(s);
    }
    for (uint32_t i = 0; i < d->nsem; i++) d->DestroySemaphore(d->d, d->sems[i], NULL);
    pthread_mutex_lock(&lock);
    unlink_dev(d);
    Queue **q = &queues; while (*q) { Queue *x = *q; if (KEY(x->q) == d->key) { *q = x->next; free(x); } else q = &x->next; }
    pthread_mutex_unlock(&lock);
    d->DestroyDevice(dev, a);
    free(d);
}

static void add_queue(Dev *d, VkQueue q, uint32_t family) {
    if (!q) return;
    struct Inst in = inst_of(KEY(d->phys));
    PFN_vkGetPhysicalDeviceQueueFamilyProperties fp = (void *)d->gipa(in.i, "vkGetPhysicalDeviceQueueFamilyProperties");
    VkQueueFamilyProperties p[16]; uint32_t n = 16; int usable = 0;
    if (fp) {
        fp(d->phys, &n, p);
        if (family < n) usable = (p[family].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT | VK_QUEUE_TRANSFER_BIT)) != 0
            && p[family].minImageTransferGranularity.width == 1 && p[family].minImageTransferGranularity.height == 1;
    }
    pthread_mutex_lock(&lock);
    Queue *e = queues; while (e && e->q != q) e = e->next;
    if (!e && (e = calloc(1, sizeof *e))) { e->q = q; e->next = queues; queues = e; }
    if (e) { e->family = family; e->usable = usable; }
    pthread_mutex_unlock(&lock);
}
static void VKAPI_CALL get_queue(VkDevice dev, uint32_t fam, uint32_t idx, VkQueue *q) {
    Dev *d = dev_of(dev); d->GetDeviceQueue(dev, fam, idx, q); add_queue(d, *q, fam);
}
static void VKAPI_CALL get_queue2(VkDevice dev, const VkDeviceQueueInfo2 *i, VkQueue *q) {
    Dev *d = dev_of(dev); d->GetDeviceQueue2(dev, i, q);
    if (!(i->flags & VK_DEVICE_QUEUE_CREATE_PROTECTED_BIT)) add_queue(d, *q, i->queueFamilyIndex);
}

static VkResult VKAPI_CALL create_swapchain(VkDevice dev, const VkSwapchainCreateInfoKHR *ci, const VkAllocationCallbacks *a, VkSwapchainKHR *out) {
    Dev *d = dev_of(dev);
    VkSwapchainCreateInfoKHR c = *ci;
    struct Inst in = inst_of(KEY(d->phys));
    PFN_vkGetPhysicalDeviceSurfaceCapabilitiesKHR sc = (void *)d->gipa(in.i, "vkGetPhysicalDeviceSurfaceCapabilitiesKHR");
    VkSurfaceCapabilitiesKHR caps;
    if (global && !shm) { pthread_mutex_lock(&lock); if (!tried) { tried = 1; start_helper(); } pthread_mutex_unlock(&lock); }
    int ok = shm && swap_format(ci->imageFormat) && ci->imageArrayLayers == 1 && !(ci->flags & VK_SWAPCHAIN_CREATE_PROTECTED_BIT_KHR)
        && sc && sc(d->phys, ci->surface, &caps) == VK_SUCCESS && (caps.supportedUsageFlags & VK_IMAGE_USAGE_TRANSFER_DST_BIT);
    if (ok) c.imageUsage |= VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    VkResult r = d->CreateSwapchainKHR(dev, ok ? &c : ci, a, out);
    if (r < 0 && ok) { ok = 0; r = d->CreateSwapchainKHR(dev, ci, a, out); }
    if (r != VK_SUCCESS || !ok) return r;
    Swap *s = calloc(1, sizeof *s);
    if (!s) return r;
    s->dev = d; s->sc = *out; s->format = ci->imageFormat; s->extent = ci->imageExtent; s->n = MAX_IMAGES;
    if (d->GetSwapchainImagesKHR(dev, *out, &s->n, s->img) != VK_SUCCESS) { free(s); return r; } // more than MAX_IMAGES images: no HUD
    pthread_mutex_lock(&lock); s->next = swaps; swaps = s; pthread_mutex_unlock(&lock);
    return r;
}

static void VKAPI_CALL destroy_swapchain(VkDevice dev, VkSwapchainKHR sc, const VkAllocationCallbacks *a) {
    Dev *d = dev_of(dev);
    pthread_mutex_lock(&lock);
    Swap **p = &swaps; while (*p && !((*p)->sc == sc && (*p)->dev == d)) p = &(*p)->next;
    Swap *s = *p; if (s) *p = s->next;
    pthread_mutex_unlock(&lock);
    if (s) free_swap(s);
    d->DestroySwapchainKHR(dev, sc, a);
}

static VkResult VKAPI_CALL present(VkQueue queue, const VkPresentInfoKHR *pi) {
    Dev *d = dev_of(queue);
    if (shm) { // FPS limit: the frame waits here until its time has come
        static uint64_t next; static pthread_mutex_t pace = PTHREAD_MUTEX_INITIALIZER;
        uint32_t lim = __atomic_load_n(&shm->fps_limit, __ATOMIC_RELAXED);
        pthread_mutex_lock(&pace);
        if (lim >= 10 && lim <= 1000) {
            struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
            uint64_t now = t.tv_sec * 1000000000ull + t.tv_nsec, per = 1000000000ull / lim;
            if (next > now && next - now <= per) {
                struct timespec w = {next / 1000000000ull, next % 1000000000ull};
                while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &w, NULL) == EINTR) {}
            } else if (next > now || now - next > per) next = now; // first frame, a frame later than one period, or the limit changed
            // a frame late by less than one period keeps the schedule: the next one catches up, so the average stays at the limit
            next += per;
        } else next = 0;
        pthread_mutex_unlock(&pace);
    }
    if (shm) {
        struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
        uint64_t n = __atomic_load_n(&shm->frames, __ATOMIC_RELAXED); // two presenting threads may share a slot: minihud skips times that go back
        __atomic_store_n(&shm->time[n % RING], ts.tv_sec * 1000000000ull + ts.tv_nsec, __ATOMIC_RELAXED);
        __atomic_add_fetch(&shm->frames, 1, __ATOMIC_RELEASE);
    }
    Queue *q = FIND(Queue, queues, p->q == queue);
    if (!shm || !q || !q->usable || pi->swapchainCount != 1 || pi->waitSemaphoreCount > 16) return d->QueuePresentKHR(queue, pi);
    VkSwapchainKHR sc = pi->pSwapchains[0];
    Swap *s = FIND(Swap, swaps, p->sc == sc && p->dev == d);
    uint32_t i = pi->pImageIndices[0];
    if (!s || s->broken || i >= s->n) return d->QueuePresentKHR(queue, pi);
    read_picture(s);
    if (!s->version) return d->QueuePresentKHR(queue, pi);
    if (!s->pool && !prepare(s, q->family)) { s->broken = 1; return d->QueuePresentKHR(queue, pi); }
    if (s->pool_family != q->family) return d->QueuePresentKHR(queue, pi);
    if (s->busy[i]) { // the image came back from the screen, so this fence is normally signalled already
        if (d->WaitForFences(d->d, 1, &s->fence[i], VK_TRUE, 100000000) != VK_SUCCESS) return d->QueuePresentKHR(queue, pi);
        s->busy[i] = 0;
    }
    if (s->drawn[i] != s->version && !record(s, i)) { s->broken = 1; return d->QueuePresentKHR(queue, pi); }
    if (d->ResetFences(d->d, 1, &s->fence[i]) != VK_SUCCESS) return d->QueuePresentKHR(queue, pi);
    VkPipelineStageFlags stages[16];
    for (uint32_t k = 0; k < pi->waitSemaphoreCount; k++) stages[k] = VK_PIPELINE_STAGE_TRANSFER_BIT;
    VkSubmitInfo si = { .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .waitSemaphoreCount = pi->waitSemaphoreCount, .pWaitSemaphores = pi->pWaitSemaphores,
        .pWaitDstStageMask = stages, .commandBufferCount = 1, .pCommandBuffers = &s->cmd[i], .signalSemaphoreCount = 1, .pSignalSemaphores = &s->sem[i] };
    if (d->QueueSubmit(queue, 1, &si, s->fence[i]) != VK_SUCCESS) { s->broken = 1; return d->QueuePresentKHR(queue, pi); }
    s->busy[i] = 1;
    VkPresentInfoKHR p2 = *pi;
    p2.waitSemaphoreCount = 1; p2.pWaitSemaphores = &s->sem[i];
    return d->QueuePresentKHR(queue, &p2);
}

static const struct { const char *name; PFN_vkVoidFunction f; } hooks[] = {
    {"vkGetDeviceQueue", (PFN_vkVoidFunction)get_queue}, {"vkGetDeviceQueue2", (PFN_vkVoidFunction)get_queue2},
    {"vkCreateSwapchainKHR", (PFN_vkVoidFunction)create_swapchain}, {"vkDestroySwapchainKHR", (PFN_vkVoidFunction)destroy_swapchain},
    {"vkQueuePresentKHR", (PFN_vkVoidFunction)present}, {"vkDestroyDevice", (PFN_vkVoidFunction)destroy_device},
};

EXPORT int minihud_shared_size(void) { return sizeof(Shared); } // the script checks that both sides agree

EXPORT PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice dev, const char *name) {
    if (!strcmp(name, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr;
    Dev *d = dev_of(dev);
    PFN_vkVoidFunction next = d ? d->gdpa(dev, name) : NULL;
    if (next) for (size_t i = 0; i < sizeof hooks / sizeof *hooks; i++) if (!strcmp(name, hooks[i].name)) return hooks[i].f;
    return next;
}

EXPORT PFN_vkVoidFunction VKAPI_CALL vkGetInstanceProcAddr(VkInstance inst, const char *name) {
    if (!strcmp(name, "vkGetInstanceProcAddr")) return (PFN_vkVoidFunction)vkGetInstanceProcAddr;
    if (!strcmp(name, "vkCreateInstance")) return (PFN_vkVoidFunction)create_instance;
    if (!strcmp(name, "vkCreateDevice")) return (PFN_vkVoidFunction)create_device; // MangoHud asks for it without an instance
    if (!strcmp(name, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr;
    if (!inst) return NULL;
    struct Inst in = inst_of(KEY(inst));
    PFN_vkVoidFunction next = in.gipa ? in.gipa(inst, name) : NULL;
    if (next) for (size_t i = 0; i < sizeof hooks / sizeof *hooks; i++) if (!strcmp(name, hooks[i].name)) return hooks[i].f;
    return next;
}
