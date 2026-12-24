// this belongs in apps/core/m68k_rs/src/lib.rs - Version: 4
// X-Seti - December 24 2026 - Morosa - the m68k (Rust, MIT) CPU core with its trace JIT, for Python.
//
// The same interface as apps/core/musashi/glue.c (musashi_ext.Core), so the OS layer's NativeCPU can
// run on either: Core(model, ram, read, write), execute(cycles), reset(pc, sp), reg(n) / set_reg(n, v)
// with Musashi's register numbers, set_illg(callable) for ILLEGAL (4AFC) hooks, add_ram, set_rom,
// set_fpu, set_amask, end_timeslice, cycles_run, irq_level, stopped, touches.
//
// execute() runs m68k's run_batch: decoded instructions are cached and hot loops are compiled to
// native code (Cranelift). RAM and ROM are handed to it as direct memory; everything else (the
// chipset window) goes to the Python read / write callables. An ILLEGAL comes back out of the batch
// and is offered to the Python hook outside it, so the hook can read and change everything.
// run_batch counts instructions, not cycles: execute() treats 4 cycles as one instruction.
// set_sync(f) is called as f(cycles done in this execute) before each Python access, like Musashi's,
// so the chipset's beam position follows the CPU (counted from the batch boundaries m68k reports).
// A callback that maps memory (Zorro autoconfig) or changes the interrupt level while a batch runs is
// queued: the batch ends at the next boundary and the change is made before the next one starts.

use std::cell::{Cell, RefCell};
use std::rc::Rc;

use m68k::core::memory::{FastMem, FastMemRegion, MAX_FAST_MEM_REGIONS};
use m68k::{AddressBus, BatchExit, CpuCore, CpuType};
use pyo3::buffer::PyBuffer;
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;

const CYCLES_PER_INSTRUCTION: u64 = 4;
const DETACH_MIN: u32 = 20000;

struct Region {
    base: u32,
    len: u32,
    ptr: *mut u8,
    writable: bool,
}

struct Bus {
    ram: *mut u8,
    ram_len: u32,
    regions: Vec<Region>,
    amask: u32,
    read_cb: Py<PyAny>,
    write_cb: Py<PyAny>,
    end: Rc<Cell<bool>>,
    error: Rc<RefCell<Option<PyErr>>>,
    touches: Rc<Cell<u64>>,
    sync_cb: Option<Py<PyAny>>,
    done: Rc<Cell<u64>>,                           // instructions finished before this batch
    retired: u32,                                  // instructions finished in this batch (last boundary)
}

impl Bus {
    fn sync(&self, py: Python<'_>) {
        if let Some(f) = &self.sync_cb {
            let c = (self.done.get() + self.retired as u64) * CYCLES_PER_INSTRUCTION;
            if let Err(e) = f.call1(py, (c,)) {
                self.fail(e);
            }
        }
    }

    #[inline]
    fn host(&self, a: u32, n: u32) -> Option<*mut u8> {
        if (a as u64) + (n as u64) <= self.ram_len as u64 {
            return Some(unsafe { self.ram.add(a as usize) });
        }
        for r in &self.regions {
            let o = a.wrapping_sub(r.base);
            if o < r.len && (o as u64) + (n as u64) <= r.len as u64 {
                self.touches.set(self.touches.get() + 1);
                return Some(unsafe { r.ptr.add(o as usize) });
            }
        }
        None
    }

    #[inline]
    fn host_w(&self, a: u32, n: u32) -> Option<*mut u8> {
        if (a as u64) + (n as u64) <= self.ram_len as u64 {
            return Some(unsafe { self.ram.add(a as usize) });
        }
        for r in &self.regions {
            let o = a.wrapping_sub(r.base);
            if o < r.len && (o as u64) + (n as u64) <= r.len as u64 {
                self.touches.set(self.touches.get() + 1);
                return if r.writable { Some(unsafe { r.ptr.add(o as usize) }) } else { Some(std::ptr::null_mut()) };
            }
        }
        None
    }

    fn py_read(&self, a: u32, size: u32) -> u32 {
        Python::attach(|py| {
            self.sync(py);
            match self.read_cb.call1(py, (a, size)).and_then(|v| v.extract::<u64>(py)) {
            Ok(v) => v as u32,
            Err(e) => {
                self.fail(e);
                0
            }
            }
        })
    }

    fn py_write(&self, a: u32, size: u32, v: u32) {
        Python::attach(|py| {
            self.sync(py);
            if let Err(e) = self.write_cb.call1(py, (a, size, v)) {
                self.fail(e);
            }
        })
    }

    fn fail(&self, e: PyErr) {
        let mut slot = self.error.borrow_mut();
        if slot.is_none() {
            *slot = Some(e);
        }
        self.end.set(true);
    }
}

impl AddressBus for Bus {
    fn read_byte(&mut self, a: u32) -> u8 {
        let a = a & self.amask;
        match self.host(a, 1) {
            Some(p) => unsafe { *p },
            None => self.py_read(a, 0) as u8,
        }
    }
    fn read_word(&mut self, a: u32) -> u16 {
        let a = a & self.amask;
        match self.host(a, 2) {
            Some(p) => unsafe { u16::from_be_bytes([*p, *p.add(1)]) },
            None => self.py_read(a, 1) as u16,
        }
    }
    fn read_long(&mut self, a: u32) -> u32 {
        let a = a & self.amask;
        match self.host(a, 4) {
            Some(p) => unsafe { u32::from_be_bytes([*p, *p.add(1), *p.add(2), *p.add(3)]) },
            None => self.py_read(a, 2),
        }
    }
    fn write_byte(&mut self, a: u32, v: u8) {
        let a = a & self.amask;
        match self.host_w(a, 1) {
            Some(p) if !p.is_null() => unsafe { *p = v },
            Some(_) => {}
            None => self.py_write(a, 0, v as u32),
        }
    }
    fn write_word(&mut self, a: u32, v: u16) {
        let a = a & self.amask;
        match self.host_w(a, 2) {
            Some(p) if !p.is_null() => unsafe { std::ptr::copy_nonoverlapping(v.to_be_bytes().as_ptr(), p, 2) },
            Some(_) => {}
            None => self.py_write(a, 1, v as u32),
        }
    }
    fn write_long(&mut self, a: u32, v: u32) {
        let a = a & self.amask;
        match self.host_w(a, 4) {
            Some(p) if !p.is_null() => unsafe { std::ptr::copy_nonoverlapping(v.to_be_bytes().as_ptr(), p, 4) },
            Some(_) => {}
            None => self.py_write(a, 2, v),
        }
    }
    fn take_boundary_request(&mut self) -> bool {
        self.end.get()
    }
    fn batch_boundary(&mut self, retired: u32, _pc: u32, _sr: u16) -> bool {
        self.retired = retired;
        self.end.get()
    }
    fn wants_batch_boundaries(&mut self) -> bool {
        self.sync_cb.is_some()
    }
    // Memory below the address mask goes straight to the windows; an access above it (a 24-bit
    // machine's mirror) misses them and comes through the bus, which masks it.
    fn fast_mem(&mut self) -> Option<FastMem> {
        if self.ram_len == 0 || self.ram_len - 1 > self.amask {
            return None;
        }
        Some(FastMem { ptr: self.ram, base: 0, len: self.ram_len })
    }
    fn fast_mem_regions(&mut self) -> [Option<FastMemRegion>; MAX_FAST_MEM_REGIONS] {
        let mut out = [None; MAX_FAST_MEM_REGIONS];
        let mask = self.amask;
        for (slot, r) in out.iter_mut().zip(self.regions.iter().filter(|r| r.len > 0 && r.base.wrapping_add(r.len - 1) <= mask && r.base <= mask)) {
            *slot = Some(FastMemRegion { ptr: r.ptr, base: r.base, len: r.len, writable: r.writable });
        }
        out
    }
}

/// One run_batch call handed to a thread without Python's lock. The pointers are to the Core's own CPU
/// and bus, borrowed for the call by execute(), which waits for it.
struct Batch {
    cpu: *mut CpuCore,
    bus: *mut Bus,
    left: u32,
}
unsafe impl Send for Batch {}

impl Batch {
    fn run(self) -> m68k::BatchResult {
        unsafe { (*self.cpu).run_batch(&mut *self.bus, self.left, &[]) }
    }
}

fn cpu_type(model: u32) -> PyResult<CpuType> {
    Ok(match model {
        68000 => CpuType::M68000,
        68010 => CpuType::M68010,
        68020 => CpuType::M68020,
        68030 => CpuType::M68030,
        68040 => CpuType::M68040,
        68060 => CpuType::M68060,
        _ => return Err(PyValueError::new_err(format!("no 68k model {model}"))),
    })
}

/// A 68k CPU on the m68k Rust core (interface as musashi_ext.Core).
#[pyclass]
struct Core {
    cpu: RefCell<CpuCore>,
    bus: RefCell<Bus>,
    bufs: RefCell<Vec<PyBuffer<u8>>>,
    illg: RefCell<Option<Py<PyAny>>>,
    end: Rc<Cell<bool>>,
    error: Rc<RefCell<Option<PyErr>>>,
    touches: Rc<Cell<u64>>,
    irq: Cell<u8>,
    irq_new: Cell<bool>,
    pc_seen: Cell<(u32, u32)>,                     // PC and PPC at the last batch exit, for reads during one
    pending: RefCell<Vec<Region>>,
    done: Rc<Cell<u64>>,
    model: u32,
}

// Morosa creates the core in one thread and runs it in the machine's worker thread. Every use goes
// through Python, under its lock (abi3 builds have the GIL), so one thread at a time touches it.
unsafe impl Send for Core {}
unsafe impl Sync for Core {}

fn buffer(obj: &Bound<'_, PyAny>) -> PyResult<(PyBuffer<u8>, *mut u8, u32)> {
    let b = PyBuffer::<u8>::get(obj)?;
    if !b.is_c_contiguous() {
        return Err(PyValueError::new_err("memory must be contiguous"));
    }
    let ptr = b.buf_ptr() as *mut u8;
    let len = b.len_bytes() as u32;
    Ok((b, ptr, len))
}

impl Core {
    /// Map queued memory and take a queued interrupt level; while a batch runs, ask it to end instead.
    fn apply_pending(&self) -> PyResult<()> {
        let Ok(mut bus) = self.bus.try_borrow_mut() else {
            self.end.set(true);
            return Ok(());
        };
        for r in self.pending.borrow_mut().drain(..) {
            if r.writable {
                if bus.regions.len() >= MAX_FAST_MEM_REGIONS {
                    return Err(PyRuntimeError::new_err("too many memory regions"));
                }
                bus.regions.insert(0, r);
            } else {
                bus.regions.retain(|x| x.writable);
                bus.regions.push(r);
            }
        }
        drop(bus);
        if self.irq_new.get() {
            if let Ok(mut cpu) = self.cpu.try_borrow_mut() {
                cpu.set_irq(self.irq.get());
                self.irq_new.set(false);
            }
        }
        Ok(())
    }
}

#[pymethods]
impl Core {
    #[new]
    fn new(model: u32, ram: &Bound<'_, PyAny>, read: Py<PyAny>, write: Py<PyAny>) -> PyResult<Self> {
        let (b, ptr, len) = buffer(ram)?;
        let end = Rc::new(Cell::new(false));
        let error = Rc::new(RefCell::new(None));
        let touches = Rc::new(Cell::new(0));
        let done = Rc::new(Cell::new(0));
        let mut cpu = CpuCore::new();
        cpu.set_cpu_type(cpu_type(model)?);
        cpu.fpu_present = model >= 68020;
        let bus = Bus {
            ram: ptr,
            ram_len: len,
            regions: Vec::new(),
            amask: 0xFFFF_FFFF,
            read_cb: read,
            write_cb: write,
            end: end.clone(),
            error: error.clone(),
            touches: touches.clone(),
            sync_cb: None,
            done: done.clone(),
            retired: 0,
        };
        Ok(Core {
            cpu: RefCell::new(cpu),
            bus: RefCell::new(bus),
            bufs: RefCell::new(vec![b]),
            illg: RefCell::new(None),
            end,
            error,
            touches,
            irq: Cell::new(0),
            irq_new: Cell::new(false),
            pc_seen: Cell::new((0, 0)),
            pending: RefCell::new(Vec::new()),
            done,
            model,
        })
    }

    /// 0 no FPU, 1 external (68881 / 68882), 2 internal (68040)
    fn set_fpu(&self, n: u32) {
        self.cpu.borrow_mut().fpu_present = n != 0 && self.model >= 68020;
    }

    fn set_amask(&self, m: u32) {
        self.bus.borrow_mut().amask = m;
    }

    fn set_rom(&self, rom: &Bound<'_, PyAny>, base: u32) -> PyResult<()> {
        let (b, ptr, len) = buffer(rom)?;
        self.bufs.borrow_mut().push(b);
        self.pending.borrow_mut().push(Region { base, len, ptr, writable: false });
        self.apply_pending()
    }

    fn add_ram(&self, base: u32, buf: &Bound<'_, PyAny>) -> PyResult<()> {
        let (b, ptr, len) = buffer(buf)?;
        self.bufs.borrow_mut().push(b);
        self.pending.borrow_mut().push(Region { base, len, ptr, writable: true });
        self.apply_pending()
    }

    fn set_trace(&self, _pcs: &Bound<'_, PyAny>) {}

    fn trace_get(&self) -> Vec<(u32, u32, u32, u32, u32, u32, u32, u32)> {
        Vec::new()
    }

    fn set_sync(&self, f: &Bound<'_, PyAny>) {
        self.bus.borrow_mut().sync_cb = if f.is_none() { None } else { Some(f.clone().unbind()) };
    }

    fn set_illg(&self, f: &Bound<'_, PyAny>) {
        *self.illg.borrow_mut() = if f.is_none() { None } else { Some(f.clone().unbind()) };
    }

    fn reset(&self, pc: u32, sp: u32) {
        let mut cpu = self.cpu.borrow_mut();
        let mut bus = self.bus.borrow_mut();
        cpu.reset(&mut *bus);
        cpu.set_sr_noint_nosp(0x2700);
        cpu.dar[15] = sp;
        cpu.write_control_register(0x804, sp);
        cpu.pc = pc;
        cpu.stopped = 0;
        cpu.set_irq(0);
        self.irq.set(0);
    }

    /// Run about `cycles` worth of instructions; returns the cycles used (4 an instruction).
    fn execute(&self, py: Python<'_>, cycles: u64) -> PyResult<u64> {
        let budget = (cycles / CYCLES_PER_INSTRUCTION).max(1) as u32;
        let mut left = budget;
        self.done.set(0);
        loop {
            self.apply_pending()?;
            self.end.set(false);
            let (res, ppc) = {
                let mut cpu = self.cpu.borrow_mut();
                let mut bus = self.bus.borrow_mut();
                if cpu.stopped != 0 {
                    // run_batch doesn't wake a STOPped CPU: the cycle-counted entry takes the interrupt
                    if !cpu.check_interrupts() {
                        self.done.set(budget as u64); // like Musashi: a stopped CPU uses the whole piece
                        break;
                    }
                    cpu.execute(&mut *bus, 1);
                    cpu.stopped = 0;
                }
                // Run without Python's lock, so the window can draw on another core meanwhile; the bus
                // takes the lock back only for its Python callbacks (the chipset window).
                bus.retired = 0;
                let job = Batch { cpu: &mut *cpu as *mut CpuCore, bus: &mut *bus as *mut Bus, left };
                // Only long pieces are worth handing the lock over: the full machine runs one scan line
                // at a time, where the switch would cost more than the line.
                let r = if left >= DETACH_MIN { py.detach(move || job.run()) } else { job.run() };
                self.pc_seen.set((cpu.pc, cpu.ppc));
                (r, cpu.ppc)
            };
            left = left.saturating_sub(res.instructions);
            self.done.set(self.done.get() + res.instructions as u64);
            match res.exit {
                BatchExit::Stopped => {
                    if !self.cpu.borrow().check_interrupts() {
                        self.done.set(budget as u64);
                        break;
                    }
                }
                BatchExit::BudgetExhausted | BatchExit::BoundaryRequested => break,
                BatchExit::WatchedPc { .. } => break,
                BatchExit::IllegalInstruction { opcode } => {
                    let hook = self.illg.borrow().as_ref().map(|f| f.clone_ref(py));
                    let handled = match hook {
                        Some(f) if opcode == 0x4AFC => {
                            let r = f.call1(py, (ppc,))?;
                            r.is_truthy(py)?
                        }
                        _ => false,
                    };
                    if !handled {
                        let mut cpu = self.cpu.borrow_mut();
                        cpu.take_illegal_exception(&mut *self.bus.borrow_mut());
                    }
                    left = left.saturating_sub(1);
                    self.done.set(self.done.get() + 1);
                }
                BatchExit::AlineTrap { .. } => {
                    self.cpu.borrow_mut().take_aline_exception(&mut *self.bus.borrow_mut());
                }
                BatchExit::FlineTrap { .. } => {
                    self.cpu.borrow_mut().take_fline_exception(&mut *self.bus.borrow_mut());
                }
                BatchExit::TrapInstruction { trap_num } => {
                    self.cpu.borrow_mut().take_trap_exception(&mut *self.bus.borrow_mut(), trap_num);
                }
                BatchExit::Breakpoint { .. } => {
                    self.cpu.borrow_mut().take_bkpt_exception(&mut *self.bus.borrow_mut());
                }
            }
            if let Some(e) = self.error.borrow_mut().take() {
                return Err(e);
            }
            if self.end.get() || left == 0 {
                break;
            }
        }
        if let Some(e) = self.error.borrow_mut().take() {
            return Err(e);
        }
        Ok(self.done.get() * CYCLES_PER_INSTRUCTION)
    }

    fn end_timeslice(&self) {
        self.end.set(true);
    }

    /// Cycles run so far in the current execute() (counted at batch exits).
    fn cycles_run(&self) -> u64 {
        self.done.get() * CYCLES_PER_INSTRUCTION
    }

    /// A register by Musashi's number (m68k.h m68k_register_t).
    fn reg(&self, n: u32) -> PyResult<u32> {
        let Ok(cpu) = self.cpu.try_borrow() else {
            return match n {                           // asked from a callback inside a batch
                16 => Ok(self.pc_seen.get().0),
                29 => Ok(self.pc_seen.get().1),
                31 => Ok(self.model),
                _ => Err(PyRuntimeError::new_err("CPU is running")),
            };
        };
        Ok(match n {
            0..=7 => cpu.dar[n as usize],
            8..=15 => cpu.dar[n as usize],
            16 => cpu.pc,
            17 => cpu.get_sr() as u32,
            18 => cpu.dar[15],
            19 => cpu.read_control_register(0x800),
            20 => cpu.read_control_register(0x804),
            21 => cpu.read_control_register(0x803),
            22 => cpu.sfc,
            23 => cpu.dfc,
            24 => cpu.vbr,
            25 => cpu.cacr,
            26 => cpu.read_control_register(0x802),
            29 => cpu.ppc,
            31 => self.model,
            _ => 0,
        })
    }

    fn set_reg(&self, n: u32, v: u32) -> PyResult<()> {
        let mut cpu = self.cpu.try_borrow_mut().map_err(|_| PyRuntimeError::new_err("CPU is running"))?;
        match n {
            0..=15 => cpu.dar[n as usize] = v,
            16 => cpu.pc = v,
            17 => cpu.set_sr_noint_nosp(v as u16), // like Musashi's set_reg: no stack swap here
            18 => cpu.dar[15] = v,
            19 => cpu.write_control_register(0x800, v),
            20 => cpu.write_control_register(0x804, v),
            21 => cpu.write_control_register(0x803, v),
            22 => cpu.sfc = v & 7,
            23 => cpu.dfc = v & 7,
            24 => cpu.vbr = v,
            25 => cpu.write_control_register(0x002, v),
            26 => cpu.write_control_register(0x802, v),
            29 => cpu.ppc = v,
            _ => {}
        }
        Ok(())
    }

    #[getter]
    fn get_irq_level(&self) -> u8 {
        self.irq.get()
    }

    #[setter]
    fn set_irq_level(&self, v: u8) -> PyResult<()> {
        // Always passed on: like Musashi, taking an interrupt clears the CPU's level, and the chipset
        // asserts it again before each piece of work while the request stands.
        self.irq.set(v & 7);
        self.irq_new.set(true);
        self.apply_pending()
    }

    #[getter]
    fn stopped(&self) -> bool {
        self.cpu.try_borrow().map(|c| c.stopped != 0).unwrap_or(false)
    }

    #[getter]
    fn touches(&self) -> u64 {
        self.touches.get()
    }
}

#[pymodule]
fn m68k_ext(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Core>()?;
    m.add("REG_PC", 16)?;
    m.add("REG_SR", 17)?;
    m.add("REG_SP", 18)?;
    Ok(())
}
