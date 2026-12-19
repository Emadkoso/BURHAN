using System;
using System.Runtime.InteropServices;
using NUnit.Framework;
using Burhan.CognitiveAI.Native;

namespace Burhan.CognitiveAI.Tests
{
    public class BurhanNativeInteropTests
    {
        [Test]
        public void BlittableStructSizesMatchCAbi()
        {
            Assert.AreEqual(32, Marshal.SizeOf<BurhanCellInput>());
            Assert.AreEqual(24, Marshal.SizeOf<BurhanBudgetConfig>());
        }

        [Test]
        public void NativeBrainLifecycleAndStepWorks()
        {
            BurhanBudgetConfig cfg = BurhanNative.burhan_default_config();
            IntPtr brain = BurhanNative.burhan_brain_create(42, 100.0f, ref cfg);
            Assert.AreNotEqual(IntPtr.Zero, brain);

            try
            {
                BurhanObservationInput obs = new BurhanObservationInput
                {
                    step = 1,
                    pos_x = 0,
                    pos_y = 0,
                    energy = 100.0f,
                    max_energy = 100.0f,
                    goal_x = 4,
                    goal_y = 0,
                    has_goal = 1,
                    visible_cell_count = 0,
                    visible_cells = IntPtr.Zero
                };
                BurhanNative.burhan_brain_step(brain, ref obs, out BurhanCommandOutput cmd);
                Assert.AreEqual((byte)BurhanActionType.MoveE, cmd.action);
            }
            finally
            {
                BurhanNative.burhan_brain_destroy(brain);
            }
        }
    }
}
