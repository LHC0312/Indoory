using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;
using BamBotSim.Robot;
using BamBotSim.Runtime;

namespace BamBotSim.ROS
{
    public class CmdVelSubscriber : MonoBehaviour
    {
        [SerializeField] private string topic = "/cmd_vel";
        [SerializeField] private OmniWheelController wheelController;

        private void Start()
        {
            ROSConnection.GetOrCreateInstance().Subscribe<TwistMsg>(topic, OnCmdVel);
        }

        private void OnCmdVel(TwistMsg msg)
        {
            UnityMainThreadDispatcher.Instance.Enqueue(() =>
            {
                if (wheelController != null)
                {
                    wheelController.SetTargetVelocity(msg);
                }
            });
        }
    }
}
