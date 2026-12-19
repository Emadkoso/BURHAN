// Copyright (c) 2026 Emad Koso. All rights reserved. BURHAN proprietary software; use and distribution require a separate written license.

using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace Burhan.CognitiveAI.Native
{
    public enum BurhanAdapterStatus
    {
        Ok = 0,
        InvalidArgument = 1,
        AbiMismatch = 2,
        StructTooSmall = 3,
        InvalidState = 4,
        StaleObservation = 5,
        UnknownDecision = 6,
        DuplicateFeedback = 7,
        InvalidTransition = 8,
        BufferTooSmall = 9,
        UnsupportedStateVersion = 10,
        CorruptState = 11,
        AllocationFailure = 12
    }

    public enum BurhanAdapterFeedbackStatus : uint
    {
        Accepted = 0,
        Rejected = 1,
        Completed = 2,
        Interrupted = 3,
        Failed = 4
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct BurhanDecisionId : IEquatable<BurhanDecisionId>
    {
        public ulong high;
        public ulong low;

        public bool Equals(BurhanDecisionId other)
        {
            return high == other.high && low == other.low;
        }

        public override bool Equals(object obj)
        {
            return obj is BurhanDecisionId && Equals((BurhanDecisionId)obj);
        }

        public override int GetHashCode()
        {
            unchecked { return (high.GetHashCode() * 397) ^ low.GetHashCode(); }
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct BurhanAdapterConfig
    {
        public uint struct_size;
        public uint abi_major;
        public ulong seed;
        public float max_energy;
        public BurhanBudgetConfig budget;
        public byte reserved0;
        public byte reserved1;
        public byte reserved2;
        public byte reserved3;

        public static BurhanAdapterConfig Create(
            ulong seed,
            float maxEnergy,
            BurhanBudgetConfig budget)
        {
            return new BurhanAdapterConfig
            {
                struct_size = (uint)Marshal.SizeOf(typeof(BurhanAdapterConfig)),
                abi_major = 1,
                seed = seed,
                max_energy = maxEnergy,
                budget = budget
            };
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct BurhanAdapterObservation
    {
        public uint struct_size;
        public uint abi_major;
        public ulong observation_sequence;
        public BurhanDecisionId caused_by_decision;
        public byte has_caused_by_decision;
        public byte reserved0;
        public byte reserved1;
        public byte reserved2;
        public byte reserved3;
        public byte reserved4;
        public byte reserved5;
        public byte reserved6;
        public BurhanObservationInput world;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct BurhanAdapterDecision
    {
        public uint struct_size;
        public uint abi_major;
        public BurhanDecisionId decision_id;
        public BurhanDecisionId supersedes_decision_id;
        public ulong observation_sequence;
        public byte has_superseded_decision;
        public byte reserved0;
        public byte reserved1;
        public byte reserved2;
        public byte reserved3;
        public byte reserved4;
        public byte reserved5;
        public byte reserved6;
        public BurhanCommandOutput command;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct BurhanAdapterFeedback
    {
        public uint struct_size;
        public uint abi_major;
        public BurhanDecisionId decision_id;
        public uint status;
        public uint reserved;
    }

    internal sealed class BurhanAdapterSafeHandle : SafeHandleZeroOrMinusOneIsInvalid
    {
        internal BurhanAdapterSafeHandle() : base(true) { }

        internal BurhanAdapterSafeHandle(IntPtr value) : base(true)
        {
            SetHandle(value);
        }

        protected override bool ReleaseHandle()
        {
            try
            {
                IntPtr value = handle;
                return AdapterNativeMethods.Destroy(ref value) == BurhanAdapterStatus.Ok;
            }
            catch (DllNotFoundException) { return false; }
            catch (EntryPointNotFoundException) { return false; }
            catch (BadImageFormatException) { return false; }
        }
    }

    internal static class AdapterNativeMethods
    {
        private const string Library = "burhan_core";

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_get_abi_version")]
        internal static extern uint GetAbiVersion();

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_create")]
        internal static extern BurhanAdapterStatus Create(
            ref BurhanAdapterConfig config,
            out IntPtr adapter);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_observe")]
        internal static extern BurhanAdapterStatus Observe(
            BurhanAdapterSafeHandle adapter,
            ref BurhanAdapterObservation observation);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_decide")]
        internal static extern BurhanAdapterStatus Decide(
            BurhanAdapterSafeHandle adapter,
            ref BurhanAdapterDecision decision);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_request_cancel")]
        internal static extern BurhanAdapterStatus RequestCancel(
            BurhanAdapterSafeHandle adapter,
            BurhanDecisionId decisionId);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_feedback")]
        internal static extern BurhanAdapterStatus Feedback(
            BurhanAdapterSafeHandle adapter,
            ref BurhanAdapterFeedback feedback);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_save")]
        internal static extern BurhanAdapterStatus Save(
            BurhanAdapterSafeHandle adapter,
            IntPtr buffer,
            ulong capacity,
            out ulong requiredSize);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_load")]
        internal static extern BurhanAdapterStatus Load(
            IntPtr buffer,
            ulong bufferSize,
            out IntPtr adapter);

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl,
            EntryPoint = "burhan_adapter_destroy")]
        internal static extern BurhanAdapterStatus Destroy(ref IntPtr adapter);
    }

    public sealed class BurhanUniversalAdapter : IDisposable
    {
        private readonly BurhanAdapterSafeHandle _handle;

        private BurhanUniversalAdapter(IntPtr handle)
        {
            _handle = new BurhanAdapterSafeHandle(handle);
        }

        public static bool TryCreate(
            BurhanAdapterConfig config,
            out BurhanUniversalAdapter adapter,
            out BurhanAdapterStatus status,
            out string error)
        {
            adapter = null;
            error = null;
            try
            {
                uint version = AdapterNativeMethods.GetAbiVersion();
                if ((version >> 16) != config.abi_major)
                {
                    status = BurhanAdapterStatus.AbiMismatch;
                    error = "Loaded native library has an incompatible adapter ABI.";
                    return false;
                }

                config.struct_size = (uint)Marshal.SizeOf(typeof(BurhanAdapterConfig));
                IntPtr handle;
                status = AdapterNativeMethods.Create(ref config, out handle);
                if (status != BurhanAdapterStatus.Ok)
                {
                    error = "Native adapter creation failed: " + status;
                    return false;
                }
                if (handle == IntPtr.Zero)
                {
                    status = BurhanAdapterStatus.InvalidState;
                    error = "Native adapter creation returned a null handle.";
                    return false;
                }
                adapter = new BurhanUniversalAdapter(handle);
                return true;
            }
            catch (DllNotFoundException ex)
            {
                status = BurhanAdapterStatus.InvalidState;
                error = ex.Message;
            }
            catch (EntryPointNotFoundException ex)
            {
                status = BurhanAdapterStatus.AbiMismatch;
                error = ex.Message;
            }
            catch (BadImageFormatException ex)
            {
                status = BurhanAdapterStatus.InvalidState;
                error = ex.Message;
            }
            return false;
        }

        public BurhanAdapterStatus Observe(
            ulong sequence,
            BurhanObservationInput world,
            BurhanCellInput[] cells,
            bool hasCause,
            BurhanDecisionId causedBy)
        {
            if (IsUnavailable) return BurhanAdapterStatus.InvalidState;
            cells = cells ?? new BurhanCellInput[0];
            GCHandle pin = default(GCHandle);
            try
            {
                if (cells.Length > 0) pin = GCHandle.Alloc(cells, GCHandleType.Pinned);
                world.visible_cell_count = cells.Length;
                world.visible_cells = cells.Length > 0 ? pin.AddrOfPinnedObject() : IntPtr.Zero;
                BurhanAdapterObservation observation = new BurhanAdapterObservation
                {
                    struct_size = (uint)Marshal.SizeOf(typeof(BurhanAdapterObservation)),
                    abi_major = 1,
                    observation_sequence = sequence,
                    caused_by_decision = causedBy,
                    has_caused_by_decision = hasCause ? (byte)1 : (byte)0,
                    world = world
                };
                return AdapterNativeMethods.Observe(_handle, ref observation);
            }
            finally
            {
                if (pin.IsAllocated) pin.Free();
            }
        }

        public BurhanAdapterStatus Decide(out BurhanAdapterDecision decision)
        {
            decision = new BurhanAdapterDecision
            {
                struct_size = (uint)Marshal.SizeOf(typeof(BurhanAdapterDecision)),
                abi_major = 1
            };
            if (IsUnavailable) return BurhanAdapterStatus.InvalidState;
            return AdapterNativeMethods.Decide(_handle, ref decision);
        }

        public BurhanAdapterStatus RequestCancel(BurhanDecisionId decisionId)
        {
            if (IsUnavailable) return BurhanAdapterStatus.InvalidState;
            return AdapterNativeMethods.RequestCancel(_handle, decisionId);
        }

        public BurhanAdapterStatus ReportFeedback(
            BurhanDecisionId decisionId,
            BurhanAdapterFeedbackStatus feedbackStatus)
        {
            if (IsUnavailable) return BurhanAdapterStatus.InvalidState;
            BurhanAdapterFeedback feedback = new BurhanAdapterFeedback
            {
                struct_size = (uint)Marshal.SizeOf(typeof(BurhanAdapterFeedback)),
                abi_major = 1,
                decision_id = decisionId,
                status = (uint)feedbackStatus
            };
            return AdapterNativeMethods.Feedback(_handle, ref feedback);
        }

        public BurhanAdapterStatus Save(out byte[] state)
        {
            state = null;
            if (IsUnavailable) return BurhanAdapterStatus.InvalidState;
            ulong required;
            BurhanAdapterStatus status = AdapterNativeMethods.Save(
                _handle, IntPtr.Zero, 0, out required);
            if (status != BurhanAdapterStatus.BufferTooSmall || required == 0 ||
                required > 64UL * 1024UL * 1024UL)
                return status == BurhanAdapterStatus.BufferTooSmall
                    ? BurhanAdapterStatus.InvalidState
                    : status;

            state = new byte[(int)required];
            GCHandle pin = GCHandle.Alloc(state, GCHandleType.Pinned);
            try
            {
                status = AdapterNativeMethods.Save(
                    _handle, pin.AddrOfPinnedObject(), required, out required);
                if (status != BurhanAdapterStatus.Ok) state = null;
                return status;
            }
            finally
            {
                pin.Free();
            }
        }

        public static bool TryLoad(
            byte[] state,
            out BurhanUniversalAdapter adapter,
            out BurhanAdapterStatus status)
        {
            adapter = null;
            if (state == null || state.Length == 0)
            {
                status = BurhanAdapterStatus.InvalidArgument;
                return false;
            }
            GCHandle pin = GCHandle.Alloc(state, GCHandleType.Pinned);
            try
            {
                IntPtr handle;
                status = AdapterNativeMethods.Load(
                    pin.AddrOfPinnedObject(), (ulong)state.Length, out handle);
                if (status != BurhanAdapterStatus.Ok || handle == IntPtr.Zero)
                    return false;
                adapter = new BurhanUniversalAdapter(handle);
                return true;
            }
            finally
            {
                pin.Free();
            }
        }

        private bool IsUnavailable
        {
            get { return _handle == null || _handle.IsClosed || _handle.IsInvalid; }
        }

        public void Dispose()
        {
            if (_handle != null) _handle.Dispose();
        }
    }
}
