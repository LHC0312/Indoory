using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;
using RosMessageTypes.Sensor;

namespace BamBotSim.Sensors
{
    public class ImuPublisher : MonoBehaviour
    {
        [SerializeField] private string topic = "/sim/imu";
        [SerializeField] private string frameId = "imu_link";
        [SerializeField] private float publishHz = 100f;
        [SerializeField] private Rigidbody robotRb;

        [Header("Noise")]
        [SerializeField] private float accelNoise = 0.01f;
        [SerializeField] private float gyroNoise = 0.001f;

        private ROSConnection _ros;
        private Vector3 _prevVelocity;
        private float _interval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _interval = 1f / publishHz;

            if (robotRb == null)
            {
                robotRb = GetComponentInParent<Rigidbody>();
            }

            if (robotRb != null)
            {
                _prevVelocity = robotRb.velocity;
            }

            _ros.RegisterPublisher<ImuMsg>(topic);
        }

        private void FixedUpdate()
        {
            _timer += Time.fixedDeltaTime;
            if (_timer < _interval)
            {
                return;
            }

            _timer -= _interval;
            Publish();
        }

        private void Publish()
        {
            if (robotRb == null)
            {
                return;
            }

            float dt = Mathf.Max(_interval, 1e-4f);

            Vector3 unityAccel = (robotRb.velocity - _prevVelocity) / dt;
            _prevVelocity = robotRb.velocity;
            unityAccel -= Physics.gravity;

            Vector3 rosAccel = new Vector3(
                unityAccel.z,
                -unityAccel.x,
                unityAccel.y
            );
            Vector3 rosAngVel = new Vector3(
                robotRb.angularVelocity.z,
                -robotRb.angularVelocity.x,
                robotRb.angularVelocity.y
            );

            rosAccel += Random.insideUnitSphere * accelNoise;
            rosAngVel += Random.insideUnitSphere * gyroNoise;

            Quaternion unityRot = transform.rotation;
            QuaternionMsg rosQuat = new QuaternionMsg(
                unityRot.z,
                -unityRot.x,
                unityRot.y,
                unityRot.w
            );

            var msg = new ImuMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                orientation = rosQuat,
                orientation_covariance = new double[9],
                angular_velocity = new Vector3Msg(rosAngVel.x, rosAngVel.y, rosAngVel.z),
                angular_velocity_covariance = new double[9],
                linear_acceleration = new Vector3Msg(rosAccel.x, rosAccel.y, rosAccel.z),
                linear_acceleration_covariance = new double[9],
            };

            _ros.Publish(topic, msg);
        }
    }
}
