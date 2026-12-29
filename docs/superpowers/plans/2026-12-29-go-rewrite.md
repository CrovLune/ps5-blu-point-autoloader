# PS5 Autoloader Full Go Rewrite — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the entire Python stack (exploit chain, autoloader, web UI) with a single statically-linked Go binary that runs in a ~15MB scratch Docker image with zero Python dependency.

**Architecture:** Single Go binary with packages: `internal/offsets` (firmware data), `internal/dhcp6` (protocol layer), `internal/netmon` (AF_PACKET + event-driven PS5 detection), `internal/rop` (ROP chain builder), `internal/exploit` (ASLR bypass → GOT leak → ROP overwrite → TCP pivot), `internal/kaslr` (KASLR leak), `internal/relapse` (kernel exploit orchestrator + stages), `internal/elfldr` (payload push), `internal/webui` (HTTP + SSE + DNS config editor), `internal/config` (env/JSON config), `cmd/autoloader/main.go` (entrypoint). The exploit chain is a faithful port of the Python code — same packet layouts, same ROP sequences, same TCP protocol. Event-driven PS5 detection replaces RA polling.

**Tech Stack:** Go 1.23+, `encoding/binary` for struct packing, `syscall` for raw AF_PACKET sockets, `net/http` for web UI, embedded HTML/CSS/JS via `embed`. No external dependencies.

**Spec:** `docs/superpowers/specs/` — N/A, the Python source code IS the spec. Reference summaries at `/private/tmp/claude-501/s/726592381899/scratchpad/{offsets,rop,poc,relapse,webui}-summary.md`.

## Global Constraints

- Go 1.23+ (for `slices`, `maps` packages)
- Zero external Go dependencies — stdlib only
- Linux-only target (AF_PACKET, raw sockets) — no Windows/Scapy path
- All integer offsets are `uint64` unless noted; all packet data is little-endian unless noted (DHCPv6 headers are big-endian)
- Firmware version strings sort numerically ("2.00" < "13.60"), always in "major.minor" format with zero-padded minor
- ROP chains must produce byte-identical output to the Python version for firmware 13.60 (the hardware-verified config)
- External binaries (`external/wobkot-kexp.bin`, `external/wobkot-elfldr.elf`, `external/post_esc.bin`, `external/post_return_repair.bin`) are embedded via `//go:embed` and sent verbatim
- Docker image: multi-stage build, final stage is `scratch` or `alpine` with just the Go binary + embedded assets

## Review Focus

1. **ROP alignment**: x86-64 ABI requires 16-byte stack alignment at call sites. The Python `align()` method adds a NOP if position is at an even qword index. If the Go port miscounts, every call after that point crashes the PS5. Test: build a known chain for FW 13.60, compare byte-for-byte with Python output.
2. **Endianness in OOB leak derivation**: `derive_N_candidates` does a big-to-little byte swap on the preferred/valid lifetime fields (`struct.unpack('<I', struct.pack('>I', pref))`). Getting this wrong produces garbage N candidates and the exploit silently fails. Test: use known leak values from the 13.60 successful run.
3. **TCP MSG_WAITALL reads**: Relapse `reload_loop` uses `recvmsg(fd, msghdr, MSG_WAITALL)` with exactly `RELOAD_SIZE=0xC000` bytes. If the Go side sends fewer/more bytes, or doesn't pad, the PS5 blocks forever. Test: verify every `_send_chain` call pads to exactly 0xC000.
4. **Chain A/B alternation**: The orchestrator toggles between two memory regions. If the Go port sends to the wrong destination after any stage, the PS5 pivots into garbage. Test: log destinations and verify strict ABAB... alternation.
5. **Post-exploit RA suppression**: After a successful exploit, sending RAs causes a minutes-long black screen. The Go binary must go completely silent (no RAs, no DHCPv6) until the PS5 reboots. Test: verify no raw packets sent after success until PS5 MAC disappears and reappears.

---

### Task 1: Offsets Data Tables

**Files:**
- Create: `internal/offsets/scenet.go` — SCENET map
- Create: `internal/offsets/lc_gadgets.go` — LC_GADGETS map
- Create: `internal/offsets/lk_wrappers.go` — LK_WRAPPERS map
- Create: `internal/offsets/kernel.go` — KERNEL map
- Create: `internal/offsets/relapse.go` — RELAPSE_OFFSETS + RELAPSE_COMMON + RELAPSE_TUNE
- Create: `internal/offsets/types.go` — struct types for each table
- Create: `internal/offsets/lookup.go` — `GetFW()` helper + firmware listing
- Create: `cmd/offsets-gen/main.go` — Python→Go code generator (one-shot tool)
- Test: `internal/offsets/offsets_test.go`

**Interfaces:**
- Produces: `offsets.ScenetEntry`, `offsets.LCEntry`, `offsets.LKEntry`, `offsets.KernelEntry`, `offsets.RelapseEntry`, `offsets.RelapseTune`, `offsets.RelapseCommon`
- Produces: `offsets.GetScenet(fw string) (ScenetEntry, error)`, `offsets.GetLC(fw string) (LCEntry, error)`, `offsets.GetLK(fw string) (LKEntry, error)`, `offsets.GetKernel(fw string) (KernelEntry, error)`, `offsets.GetRelapse(fw string) (RelapseEntry, error)`
- Produces: `offsets.FullFirmwareVersions() []string`, `offsets.ScenetOnlyVersions() []string`

- [ ] **Step 1: Define Go struct types in `types.go`**

`ScenetEntry` with 22 required fields as `uint64` + `NRange [2]uint64` + 9 optional as `*uint64`. `LCEntry` with 12 required + 4 optional `*uint64`. `LKEntry` with 24 required + 1 optional. `KernelEntry` with 4 required. `RelapseEntry` with nested structs for OID A/B/C + scalar fields. `RelapseCommon` with nested `AioGroup`, `AioIdTable`, `Pipe`, `Filedesc`, `Fdt`, `Dynlib` structs. `RelapseTune` with `Waiters`, `Requests`, `ChurnBefore`, etc.

- [ ] **Step 2: Write code generator `cmd/offsets-gen/main.go`**

Reads `ps5-blu-point/offsets.py` and `ps5-blu-point/chains/relapse_offsets.py`, parses Python dict literals with regex/text processing, outputs Go source files with map literals. Run once to produce the data files.

- [ ] **Step 3: Run generator to produce scenet.go, lc_gadgets.go, lk_wrappers.go, kernel.go, relapse.go**

Run: `go run cmd/offsets-gen/main.go`

- [ ] **Step 4: Implement `GetFW()` helpers in `lookup.go`**

Generic lookup with sorted firmware list for error messages.

- [ ] **Step 5: Write tests in `offsets_test.go`**

Verify: 57 SCENET entries, 56 LC/LK/KERNEL/RELAPSE entries. Spot-check FW 13.60 values against Python. Verify `FullFirmwareVersions()` returns 56 entries sorted. Verify unknown FW returns error.

- [ ] **Step 6: Run tests, commit**

Run: `go test ./internal/offsets/ -v`

---

### Task 2: DHCPv6 Protocol Layer

**Files:**
- Create: `internal/dhcp6/protocol.go` — constants, packet build/parse
- Create: `internal/dhcp6/advertise.go` — OOB advertise, GOT leak, ROP overwrite crafting
- Create: `internal/dhcp6/derive.go` — N candidate derivation from leak
- Test: `internal/dhcp6/protocol_test.go`

**Interfaces:**
- Consumes: `offsets.ScenetEntry` (for `NRange`, `NAlign`, `BufHdr`, `PoolStart`, `PoolEnd`)
- Produces: `dhcp6.Option(optType uint16, data []byte) []byte`
- Produces: `dhcp6.Message(msgType byte, txid []byte, options []byte) []byte`
- Produces: `dhcp6.Parse(data []byte) (msgType byte, txid []byte, opts map[uint16][]byte)`
- Produces: `dhcp6.ServerDUID() []byte`
- Produces: `dhcp6.ExtractIAID(iaNa []byte) []byte`
- Produces: `dhcp6.ExtractIAAddr(opts map[uint16][]byte) (addr []byte, pref, valid uint32)`
- Produces: `dhcp6.CraftOOBAdvertise(txid, cid, iaid []byte) []byte`
- Produces: `dhcp6.CraftShortReply(txid, cid, iaid []byte, lifetime uint32) []byte`
- Produces: `dhcp6.DeriveNCandidates(addr []byte, pref, valid uint32, sn offsets.ScenetEntry) []uint64`
- Produces: `dhcp6.MACToLinkLocal(mac net.HardwareAddr) string`

- [ ] **Step 1: Write tests for `Option`, `Message`, `Parse`, `ServerDUID`, `ExtractIAID`**

Test round-trip: build a Solicit, parse it, verify fields match. Test `ExtractIAAddr` with known IA_NA bytes from the 13.60 successful run.

- [ ] **Step 2: Implement protocol.go**

All functions use `encoding/binary` with BigEndian for DHCPv6 headers.

- [ ] **Step 3: Write tests for `DeriveNCandidates`**

Use known leak values from the 13.60 run: `bk=0x833b75a88`, `fd=0x833b76ea0`, expected primary N=`0x833b2c000`. Verify the byte-swap logic (big-to-little on pref/valid).

- [ ] **Step 4: Implement derive.go**

Port `derive_N_candidates` with the `struct.unpack('<I', struct.pack('>I', pref))` byte-swap.

- [ ] **Step 5: Write tests for `CraftOOBAdvertise`, `CraftShortReply`**

Verify packet lengths: OOB Advertise ≈ 2048 bytes, Short Reply is minimal.

- [ ] **Step 6: Implement advertise.go**

Port `craft_oob_advertise`, `craft_short_reply`. Use `StdOptions()` and `AlignmentPad()` helpers.

- [ ] **Step 7: Run all tests, commit**

---

### Task 3: ROP Chain Builder

**Files:**
- Create: `internal/rop/builder.go` — `Rop` struct with all methods
- Create: `internal/rop/wrap.go` — `Wrap()` and `BuildRtmGet()`
- Create: `internal/rop/aio.go` — `BuildAioReqs()`
- Create: `internal/rop/constants.go` — kernel struct offsets, AF_*, SOCK_*, etc
- Test: `internal/rop/rop_test.go`

**Interfaces:**
- Consumes: `offsets.LCEntry`, `offsets.LKEntry`, `offsets.ScenetEntry`
- Produces: `rop.New(N, LC, LKBase, baseAddr uint64, opts ...Option) *Rop`
- Produces: `Rop` methods: `Pos()`, `Addr(off)`, `QW(v)`, `Nop()`, `PopRdi(v)`, `PopRsi(v)`, `PopRdx(v)`, `PopRcx(v)`, `PopRax(v)`, `Store()`, `Pivot()`, `SetArgs(a1,a2,a3 uint64, a4 ...uint64)`, `SetR8(v uint64)`, `Align()`, `CallLK(name string)`, `CallN(off uint64)`, `Sleep(us uint64)`, `SysctlbynameRead(...)`, `SysctlbynameWrite(...)`, `AioMultiWaitMode0(...)`, `TcpSend(length int) int`, `RecvmsgExact(dest, size uint64) (fdSlot, destSlot int)`, `ReloadLoop(dest, size uint64)`, `RepairNetState()`, `ExitThread()`, `Halt()`, `Place(data []byte) int`, `PlaceQW(v uint64) int`, `Zeros(n int) int`, `Set(off int, v uint64)`, `StoreSlot() int`, `Target() int`, `Link(s, t int)`, `Build(autoEnding bool) []byte`
- Produces: `rop.Wrap(chain []byte, baseAddr uint64) []byte`
- Produces: `rop.BuildRtmGet() []byte`
- Produces: `rop.BuildAioReqs(count, fd int, nbyte uint64, bufAddr, resultAddr uint64) []byte`

- [ ] **Step 1: Write constants.go with all kernel struct offsets**

Port `PROC_P_UCRED=0x40`, `AF_ROUTE=17`, `RTM_VERSION=5`, `AIO_REQ_SIZE=0x28`, etc.

- [ ] **Step 2: Implement core Rop struct and position/emit methods in builder.go**

`buf []byte`, `links []link`, `pos() int`, `addr(off) int`, `qw(v)`, `nop()`, `popRdi/Rsi/Rcx/Rax(v)`, `store()`, `pivot()`. All append `binary.LittleEndian.PutUint64` to buf.

- [ ] **Step 3: Implement firmware-aware methods: `PopRdx`, `SetArgs`, `SetR8`**

`PopRdx`: check if `LC.PopRdx != nil` (6.xx+), else use `LC.MovRdxRsi` (4.xx–5.xx). `SetArgs`: on 4.xx–5.xx set RDX before RSI. `SetR8`: 8.xx+ uses LK gadgets, 4.xx–7.xx uses LC gadgets.

- [ ] **Step 4: Implement high-level helpers**

`CallLK`, `CallN`, `Sleep`, `Notif`, `SysctlbynameRead`, `SysctlbynameWrite`, `SysctlRead`, `IoctlN`, `AioMultiWaitMode0`.

- [ ] **Step 5: Implement net state repair methods**

`RepairNetState`, `RepairTimerMgr`, `RepairListsOnly`, `ReleaseSync`, `Phase0` — two code paths for sync objects: direct (2.xx–5.xx) vs pointer table (6.xx+).

- [ ] **Step 6: Implement TCP I/O and chain reload**

`TcpSend(length)`, `RecvmsgExact(dest, size)`, `ReloadLoop(dest, size)`, `ReloadLoopSelected(size)`.

- [ ] **Step 7: Implement lifecycle/build**

`Halt()`, `ExitThread()`, `Place()`, `PlaceQW()`, `Zeros()`, `Set()`, `StoreSlot()`, `Target()`, `Link()`, `Build()`, `Validate()`.

- [ ] **Step 8: Implement wrap.go and aio.go**

`Wrap()`: 0x50 byte header with `[+0x38]=baseAddr+0x48`, chain at `[+0x50]`. `BuildRtmGet()`: 0x1EF byte RTM_GET message. `BuildAioReqs()`: array of 0x28 byte AIO request structs.

- [ ] **Step 9: Write tests**

Build a KASLR leak chain for FW 13.60 with known N/LC/LK values, compare output length and key bytes against Python. Test `Wrap` round-trip. Test `BuildRtmGet` is exactly 0x1EF bytes. Test `SetR8` produces different output for FW 5.00 vs 13.60.

- [ ] **Step 10: Run tests, commit**

---

### Task 4: Network Monitor (Event-Driven PS5 Detection)

**Files:**
- Create: `internal/netmon/monitor.go` — AF_PACKET listener, PS5 detection, RA sender
- Create: `internal/netmon/ra.go` — Router Advertisement builder
- Test: `internal/netmon/monitor_test.go`

**Interfaces:**
- Produces: `netmon.New(iface string, ps5MAC net.HardwareAddr, ps5LL string) (*Monitor, error)`
- Produces: `Monitor.Run(ctx context.Context, events chan<- Event)`
- Produces: `Monitor.SendRA() error`
- Produces: `Monitor.SendPacket(pkt []byte, dst string) error`
- Produces: `Monitor.WaitForSolicit(ctx context.Context, timeout time.Duration) (*DHCPv6Msg, error)` — combined RA+listen
- Produces: `Monitor.WaitForReboot(ctx context.Context)` — ping until offline then online
- Produces: `type Event struct { Type EventType; Data []byte; Src string }`
- Produces: `EventType` enum: `EventPS5ARP`, `EventPS5RS`, `EventDHCP6Solicit`, `EventPS5Offline`

- [ ] **Step 1: Implement AF_PACKET raw socket creation and frame parsing in monitor.go**

Open `AF_PACKET/SOCK_RAW/ETH_P_ALL`, bind to interface. Parse Ethernet frames, filter by PS5 MAC. Extract IPv6 next-header, classify: ARP (ethertype 0x0806), RS (ICMPv6 type 133), DHCPv6 Solicit (UDP dst 547, msg type 1).

- [ ] **Step 2: Implement RA builder in ra.go**

Port `send_ra()`: build 56-byte ICMPv6 RA with M=1 O=1, prefix 2001:d20::/64, source LLA. Send via `AF_INET6/SOCK_RAW/IPPROTO_ICMPV6` with `IPV6_MULTICAST_HOPS=255`, `SO_BINDTODEVICE`.

- [ ] **Step 3: Implement event-driven `Run()` loop**

Idle: watch for PS5 MAC on raw socket. On ARP/RS from PS5 → send targeted RA → emit event. On DHCPv6 Solicit from PS5 → parse DHCPv6 payload → emit `EventDHCP6Solicit` with parsed message.

- [ ] **Step 4: Implement `WaitForSolicit()` — combined RA sending + Solicit capture**

Send RA, then listen for Solicits from PS5's link-local. Filter non-PS5 Solicits. Resend RA periodically. Used by the exploit chain.

- [ ] **Step 5: Implement `SendPacket()` for DHCPv6 responses**

Send DHCPv6 Advertise/Reply via the UDP socket to PS5's link-local on port 546.

- [ ] **Step 6: Implement `WaitForReboot()`**

Ping PS5 every 5s until offline, then every 3s until back online.

- [ ] **Step 7: Write tests**

Test RA packet is 56 bytes with correct flags. Test MAC filtering. Test DHCPv6 frame parsing with captured bytes.

- [ ] **Step 8: Run tests, commit**

---

### Task 5: Exploit Chain (ASLR → GOT → ROP → TCP Pivot)

**Files:**
- Create: `internal/exploit/exploit.go` — main exploit orchestrator
- Create: `internal/exploit/aslr.go` — Exchange 1: ASLR bypass
- Create: `internal/exploit/got_leak.go` — Exchange 2: GOT leak (combined unlink + timer chain)
- Create: `internal/exploit/rop_overwrite.go` — Exchange 3b: ROP overwrite + TCP pivot
- Create: `internal/exploit/packets.go` — `CraftGOTLeakDirect`, `CraftROPOverwrite` packet builders
- Test: `internal/exploit/exploit_test.go`

**Interfaces:**
- Consumes: `netmon.Monitor`, `dhcp6.*`, `rop.*`, `offsets.*`
- Produces: `exploit.Run(ctx context.Context, mon *netmon.Monitor, cfg *config.Config) (*Result, error)`
- Produces: `type Result struct { N, LC, LK, KernelBase uint64; Conn net.Conn; ConnFDLoc uint64; FW string }`

- [ ] **Step 1: Implement ASLR bypass in aslr.go**

Port the Exchange 1 loop from `exploit.py` lines 728-795: up to 15 attempts, send OOB Advertise, wait for Request, extract IA_ADDR, derive N candidates. Handle LOW_BUFFER_MIN check for 13.00.

- [ ] **Step 2: Implement GOT leak in got_leak.go**

Port `craft_got_leak_direct()` from `exploit.py` lines 174-289. Build the combined Advertise with fake chunk + timer chain + DNS overflow + session fields. Parse the timer-built Request to extract LC/LK from GOT bytes (Server ID option).

- [ ] **Step 3: Implement ROP overwrite in rop_overwrite.go**

Port `craft_rop_overwrite()` from `exploit.py` lines 461-643. Build the outer packet with timer2 callback/arg overwrite, sockaddr_in for bind(:9020), dispatcher struct, and the full TCP pivot ROP chain.

- [ ] **Step 4: Implement TCP stage (KASLR leak delivery + connection) in exploit.go**

Port lines 886-941: connect to PS5:9020 with retries, send KASLR leak payload (padded to 0x500), receive 495-byte KASLR leak, derive kernel_base from rtmsg2_ret.

- [ ] **Step 5: Implement main `Run()` orchestrator**

Wire ASLR → GOT leak → ROP overwrite → TCP → KASLR. Handle candidate iteration for GOT leak. Send short Reply to expire leases between candidates. Return `Result` with all addresses + TCP connection.

- [ ] **Step 6: Write tests**

Test `CraftGOTLeakDirect` packet size and key offsets for FW 13.60 with known N. Test `CraftROPOverwrite` packet size ≤ 2048 bytes. Test GOT extraction from known Server ID bytes.

- [ ] **Step 7: Run tests, commit**

---

### Task 6: KASLR Leak

**Files:**
- Create: `internal/kaslr/leak.go` — KASLR leak ROP chain builder
- Test: `internal/kaslr/leak_test.go`

**Interfaces:**
- Consumes: `rop.Rop`, `rop.Wrap`, `rop.BuildRtmGet`
- Produces: `kaslr.BuildLeakChain(N, LC, LK, base, connFDAddr, payloadDest uint64, settleUS int) []byte`

- [ ] **Step 1: Port `build_kaslr_leak()` from kaslr_leak.py**

Build the route socket chain: socket(AF_ROUTE) → store fd → write(rtm_buf, 0x1EF) → usleep → read(rtm_buf, 0x1EF) → memcpy conn_fd → write(conn_fd, rtm_buf) → recvmsg(conn_fd, payload_dest, 0x1000) → pivot to payload.

- [ ] **Step 2: Write test**

Build chain for FW 13.60, verify length ≤ 0x500 (1280 bytes). Verify chain starts with valid ROP gadget addresses.

- [ ] **Step 3: Run tests, commit**

---

### Task 7: Relapse Kernel Exploit Orchestrator

**Files:**
- Create: `internal/relapse/orchestrator.go` — `Orchestrator` struct, `Run()`, chain send protocol
- Create: `internal/relapse/stages.go` — all `stage_*` ROP chain builders
- Create: `internal/relapse/priv_esc.go` — privilege escalation, process walk
- Create: `internal/relapse/shellcode.go` — JIT, binary loading, mega shellcode, segment repair
- Create: `internal/relapse/bootstrap.go` — `BuildBootstrapChain()`
- Test: `internal/relapse/relapse_test.go`

**Interfaces:**
- Consumes: `rop.*`, `offsets.*`
- Produces: `relapse.NewOrchestrator(conn net.Conn, N, LC, LK, kbase uint64, fw string) (*Orchestrator, error)`
- Produces: `Orchestrator.Run() (bool, error)`
- Produces: `relapse.BuildBootstrapChain(N, LC, LK uint64, payloadDest uint64, kbase uint64, ko offsets.KernelEntry) []byte`

- [ ] **Step 1: Implement chain send protocol in orchestrator.go**

`sendChain(chain []byte)`: wrap → pad to `RELOAD_SIZE=0xC000` → TCP_NODELAY → sendall. Toggle A/B destination. `recvExact(n int) []byte` helper. `newRop() *rop.Rop` targeting current destination.

- [ ] **Step 2: Implement Phase 0 stages: relocate_workarea, copy_conn_fd**

`stageRelocateWorkarea(size)`: mmap anonymous RW, recv base address, send selected offsets. `stageCopyConnFd(dest)`: memcpy TCP fd to new location.

- [ ] **Step 3: Implement Phase 1-2 stages: park_workers, setup_batch**

`stageParkWorkers()`: socketpair + AIO reads that block. `stageSetupBatch(batchIdx)`: create socketpairs + AIO reads, collect IDs and states.

- [ ] **Step 4: Implement Phase 3-5: arm_oid, steer_window**

`stageWriteTest(name, testVal)`, `stageRaceLoad(ids, count, targets)`, `stageRaceFire(count, uafOnly)`, `stageCancelAndTest(ids, ci, name, val)`. `armOID()` with up to 5 attempts. `steerWindow()` for OID A → OID B targeting.

- [ ] **Step 5: Implement Phase 6-7: OID C prep, kernel R/W primitives**

`stageKwrite32Batch(writes)`, `stageKreadBatch(addrs)`. Higher-level `kwrite32(addr, val)`, `kread32Batch(addrs)`, `kread64(addr)`.

- [ ] **Step 6: Implement Phase 8-9: allproc walk, privilege escalation in priv_esc.go**

`findProcess()`: getpid via ROP, walk allproc list. `escalatePrivileges()`: batched kwrite32 for UIDs, prison, caps, attrs, filesystem roots, dynlib, eboot segments.

- [ ] **Step 7: Implement Phase 10-11: shellcode loading, mega args, segment repair in shellcode.go**

`stageJitshmCreate`, `stageMmapFd`, `stageRecvInto`, `stageCallShellcode`. Build 832B mega args struct. Load embedded `post_esc.bin`, `wobkot-kexp.bin`, `wobkot-elfldr.elf`. Patch `post_esc.bin` with 6 u32 replacements. Segment repair via crossed pipes.

- [ ] **Step 8: Implement Phase 12: stage_done**

Notification → "DONE" over TCP → close → repair timer/session → release sync → exit thread.

- [ ] **Step 9: Implement bootstrap chain in bootstrap.go**

Port `build_chain_relapse()`: pipe pair → echo 0xDEADBEEF/0xCAFEF00D → reload_loop into CHAIN_B.

- [ ] **Step 10: Wire full `Run()` flow in orchestrator.go**

12 phases in sequence with logging and timing.

- [ ] **Step 11: Write tests**

Test bootstrap chain length. Test mega args struct is exactly 832 bytes. Test chain A/B alternation tracking.

- [ ] **Step 12: Run tests, commit**

---

### Task 8: ELF Loader (Payload Push)

**Files:**
- Create: `internal/elfldr/push.go` — elfldr connection + payload delivery
- Test: `internal/elfldr/push_test.go`

**Interfaces:**
- Produces: `elfldr.WaitForELFLdr(host string, port int, timeout time.Duration) error`
- Produces: `elfldr.PushPayload(host string, port int, path string, retries int) error`

- [ ] **Step 1: Implement `WaitForELFLdr` — poll TCP connect**

Retry `net.DialTimeout` every 500ms until success or timeout.

- [ ] **Step 2: Implement `PushPayload` — send ELF + SHUT_WR**

Read file, connect, sendall, `shutdown(SHUT_WR)`, sleep 250ms, drain recv, close. Retry on failure.

- [ ] **Step 3: Write tests, commit**

---

### Task 9: Config + Web UI + DNS Editor

**Files:**
- Modify: `internal/config/config.go` — already started, complete it
- Create: `internal/webui/server.go` — HTTP server, routes, SSE
- Create: `internal/webui/supervisor.go` — process manager (now manages exploit loop, not Python)
- Create: `internal/webui/dns.go` — DNS config CRUD (read/write `dns/dnsmasq.conf`)
- Create: `internal/webui/static/index.html` — embedded HTML (port from webui/)
- Create: `internal/webui/static/style.css` — embedded CSS
- Create: `internal/webui/static/app.js` — embedded JS (add DNS config tab)
- Test: `internal/webui/webui_test.go`

**Interfaces:**
- Consumes: `config.Config`, `offsets.FullFirmwareVersions()`
- Produces: `webui.New(cfg *config.Config, exploitFn func(context.Context) error) *Server`
- Produces: `Server.ListenAndServe() error`

- [ ] **Step 1: Implement HTTP server with routes in server.go**

Port all GET/POST endpoints from webui.py. Static files via `embed.FS`. JSON responses via `encoding/json`.

- [ ] **Step 2: Implement SSE log streaming**

Ring buffer with condition variable. `GET /api/logs/stream` sends `event: snapshot` then incremental `event: log`.

- [ ] **Step 3: Implement supervisor in supervisor.go**

States: stopped/running/succeeded/retrying/config_error. Instead of spawning Python subprocess, calls the Go exploit loop directly in a goroutine. Start/Stop/Restart via channels.

- [ ] **Step 4: Implement DNS config editor in dns.go**

`GET /api/dns/config` — read and parse `dns/dnsmasq.conf`, return structured JSON with blocked domains, exceptions, upstreams. `POST /api/dns/config` — write updated dnsmasq.conf, signal dnsmasq container reload (`docker exec ps5-dns kill -HUP 1` or write + docker restart).

- [ ] **Step 5: Port HTML/CSS/JS with DNS config tab**

Add a "DNS Rules" tab to the web UI with: list of blocked domain patterns, list of exceptions, upstream DNS servers, add/remove buttons.

- [ ] **Step 6: Write tests**

Test config loading from env. Test DNS config parse/write round-trip.

- [ ] **Step 7: Run tests, commit**

---

### Task 10: Main Entrypoint + Autoloader Loop

**Files:**
- Create: `cmd/autoloader/main.go` — entrypoint, CLI flags, main loop
- Create: `internal/autoloader/loop.go` — event-driven exploit loop
- Embed: `external/*` via `//go:embed`

**Interfaces:**
- Consumes: all internal packages

- [ ] **Step 1: Implement main.go**

Parse CLI flags (mirror Python's argparse). Load config from env/flags. Initialize logger, monitor, web UI. If `WEBUI_ENABLED`: start HTTP server + supervisor. Else: run headless loop.

- [ ] **Step 2: Implement event-driven loop in loop.go**

```
idle → watch for PS5 MAC (AF_PACKET)
  → PS5 detected (ARP/RS) → send targeted RA
  → DHCPv6 Solicit received → run exploit chain
  → exploit success → push autoloader.elf to elfldr
  → go silent, wait for PS5 reboot
  → loop
```

Handle errors: config error → stop. Transient failure → retry with delay. Success → wait for reboot.

- [ ] **Step 3: Implement `--dry-run`, `--list-firmware`, `--skip-exploit` modes**

- [ ] **Step 4: Commit**

---

### Task 11: Dockerfile + Docker Compose

**Files:**
- Create: `Dockerfile.go` — multi-stage Go build
- Modify: `docker-compose.yml` — switch autoloader service to Go image

- [ ] **Step 1: Write Dockerfile.go**

```dockerfile
FROM golang:1.23-alpine AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o /autoloader ./cmd/autoloader

FROM alpine:latest
COPY --from=builder /autoloader /autoloader
COPY external/ /app/external/
ENTRYPOINT ["/autoloader"]
```

- [ ] **Step 2: Update docker-compose.yml**

Change `ps5-autoload` service to use `Dockerfile.go`, remove Python-specific volumes.

- [ ] **Step 3: Build and test**

`docker compose build && docker compose up -d`

- [ ] **Step 4: Commit**

---

### Task 12: Documentation

**Files:**
- Create: `docs/SETUP.md` — full setup guide for ZEUS deployment
- Create: `docs/FIREWALL.md` — UFW/ip6tables notes and the AF_PACKET solution
- Create: `docs/DNS.md` — nanoDNS-equivalent DNS setup
- Modify: `README.md` — update for Go rewrite

- [ ] **Step 1: Write SETUP.md**

Cover: requirements, .env configuration, PS5 network settings (static IP, DNS pointing to ZEUS), docker compose deployment, Homepage integration, first boot test.

- [ ] **Step 2: Write FIREWALL.md**

Document the ip6tables/UFW issue with multicast DHCPv6, the AF_PACKET solution, and the UFW rules needed for port 9055 (web UI) and 53 (DNS).

- [ ] **Step 3: Write DNS.md**

Document the nanoDNS-equivalent dnsmasq setup, the DNS config editor, adding/removing blocked domains.

- [ ] **Step 4: Update README.md**

Add Go rewrite section, Docker quick start, link to docs.

- [ ] **Step 5: Commit**
