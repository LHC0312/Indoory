using UnityEngine;
using RosMessageTypes.Geometry;

namespace BamBotSim.Robot
{
    [RequireComponent(typeof(Rigidbody))]
    public class OmniWheelController : MonoBehaviour
    {
        [Header("Robot Parameters")]
        [SerializeField] private float maxLinearVel = 0.5f;
        [SerializeField] private float maxAngularVel = 1.9f;
        [SerializeField] private float maxAccel = 1.0f;

        [Header("Wheel Transforms")]
        [SerializeField] private Transform wheelFront;
        [SerializeField] private Transform wheelBackLeft;
        [SerializeField] private Transform wheelBackRight;
        [SerializeField] private float wheelRadius = 0.05f;

        private Rigidbody _rb;
        private Vector3 _targetLinearVel;
        private float _targetAngularVel;
        private Vector3 _currentLinearVel;
        private float _currentAngularVel;

        private void Awake()
        {
            _rb = GetComponent<Rigidbody>();
        }

        /// <summary>
        /// ROS body frame: x=forward, y=left, z=up.
        /// Unity body frame: z=forward, -x=left, y=up.
        /// </summary>
        public void SetTargetVelocity(TwistMsg twist)
        {
            _targetLinearVel = new Vector3(
                -(float)twist.linear.y,
                0f,
                (float)twist.linear.x
            );
            _targetAngularVel = -(float)twist.angular.z;

            _targetLinearVel = Vector3.ClampMagnitude(_targetLinearVel, maxLinearVel);
            _targetAngularVel = Mathf.Clamp(_targetAngularVel, -maxAngularVel, maxAngularVel);
        }

        private void FixedUpdate()
        {
            float dt = Time.fixedDeltaTime;

            _currentLinearVel = Vector3.MoveTowards(
                _currentLinearVel,
                _targetLinearVel,
                maxAccel * dt
            );
            _currentAngularVel = Mathf.MoveTowards(
                _currentAngularVel,
                _targetAngularVel,
                maxAccel * dt * 2f
            );

            Vector3 worldLinear = transform.TransformDirection(_currentLinearVel);
            _rb.velocity = worldLinear;
            _rb.angularVelocity = new Vector3(0f, _currentAngularVel, 0f);

            AnimateWheels(dt);
        }

        private void AnimateWheels(float dt)
        {
            float speed = _currentLinearVel.magnitude;
            float wheelRotSpeed = speed / Mathf.Max(wheelRadius, 0.001f) * Mathf.Rad2Deg;

            RotateWheel(wheelFront, wheelRotSpeed * dt);
            RotateWheel(wheelBackLeft, wheelRotSpeed * dt);
            RotateWheel(wheelBackRight, wheelRotSpeed * dt);
        }

        private static void RotateWheel(Transform wheel, float deltaDegrees)
        {
            if (wheel == null)
            {
                return;
            }

            wheel.Rotate(Vector3.right, deltaDegrees, Space.Self);
        }
    }
}
