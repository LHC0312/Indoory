using System;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using BamBotSim.Runtime;

namespace BamBotSim.Robot
{
    public class ArmJointController : MonoBehaviour
    {
        [Header("Joint ArticulationBodies")]
        [SerializeField] private ArticulationBody[] leftArmJoints;
        [SerializeField] private ArticulationBody[] rightArmJoints;

        [Header("ROS")]
        [SerializeField] private string jointStateTopic = "/joint_states";

        private ROSConnection _ros;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _ros.Subscribe<JointStateMsg>(jointStateTopic, OnJointState);
        }

        private void OnJointState(JointStateMsg msg)
        {
            UnityMainThreadDispatcher.Instance.Enqueue(() =>
            {
                int count = Mathf.Min(msg.name.Length, msg.position.Length);
                for (int i = 0; i < count; i++)
                {
                    if (TryResolveJoint(msg.name[i], out bool isLeft, out int jointIndex))
                    {
                        var joints = isLeft ? leftArmJoints : rightArmJoints;
                        if (jointIndex >= 0 && jointIndex < joints.Length)
                        {
                            SetJointTarget(joints[jointIndex], (float)msg.position[i]);
                        }
                    }
                }
            });
        }

        private static bool TryResolveJoint(string jointName, out bool isLeft, out int jointIndex)
        {
            isLeft = false;
            jointIndex = -1;

            const string leftPrefix = "left_arm_joint_";
            const string rightPrefix = "right_arm_joint_";

            if (jointName.StartsWith(leftPrefix, StringComparison.Ordinal))
            {
                isLeft = true;
                return int.TryParse(jointName.Substring(leftPrefix.Length), out jointIndex)
                    && --jointIndex >= 0;
            }

            if (jointName.StartsWith(rightPrefix, StringComparison.Ordinal))
            {
                return int.TryParse(jointName.Substring(rightPrefix.Length), out jointIndex)
                    && --jointIndex >= 0;
            }

            return false;
        }

        private static void SetJointTarget(ArticulationBody joint, float targetRad)
        {
            if (joint == null)
            {
                return;
            }

            var drive = joint.xDrive;
            drive.target = targetRad * Mathf.Rad2Deg;
            joint.xDrive = drive;
        }
    }
}
