using UnityEngine;
using RosMessageTypes.BuiltinInterfaces;
using RosMessageTypes.Geometry;
using RosMessageTypes.Std;

namespace BamBotSim.Sensors
{
    public static class SensorMessageUtility
    {
        public static TimeMsg GetTimeMsg()
        {
            double time = Time.timeAsDouble;
            return new TimeMsg((int)time, (uint)((time % 1.0) * 1e9));
        }

        public static HeaderMsg BuildHeader(ref uint seq, string frameId)
        {
            return new HeaderMsg
            {
                seq = seq++,
                stamp = GetTimeMsg(),
                frame_id = frameId,
            };
        }

        public static PointMsg UnityWorldToMapPoint(Vector3 worldPosition, Vector3 originOffset)
        {
            Vector3 shifted = worldPosition - originOffset;
            return new PointMsg(shifted.x, shifted.z, shifted.y);
        }

        public static QuaternionMsg UnityForwardToMapQuaternion(Vector3 forward)
        {
            Vector3 planarForward = Vector3.ProjectOnPlane(forward, Vector3.up);
            if (planarForward.sqrMagnitude < 1e-6f)
            {
                planarForward = Vector3.right;
            }

            planarForward.Normalize();
            float yaw = Mathf.Atan2(planarForward.z, planarForward.x);
            float halfYaw = yaw * 0.5f;

            return new QuaternionMsg(
                0.0,
                0.0,
                Mathf.Sin(halfYaw),
                Mathf.Cos(halfYaw)
            );
        }

        public static PoseMsg BuildPlanarMapPose(Transform target, Vector3 originOffset)
        {
            return new PoseMsg
            {
                position = UnityWorldToMapPoint(target.position, originOffset),
                orientation = UnityForwardToMapQuaternion(target.forward),
            };
        }
    }
}
