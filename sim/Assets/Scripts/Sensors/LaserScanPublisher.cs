using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;

namespace BamBotSim.Sensors
{
    public class LaserScanPublisher : MonoBehaviour
    {
        [Header("ROS")]
        [SerializeField] private string topic = "/sim/scan";
        [SerializeField] private string frameId = "lidar_link";
        [SerializeField] private float publishHz = 10f;

        [Header("LiDAR Parameters")]
        [SerializeField] private float angleMin = 0f;
        [SerializeField] private float angleMax = 2f * Mathf.PI;
        [SerializeField] private int numSamples = 360;
        [SerializeField] private float rangeMin = 0.15f;
        [SerializeField] private float rangeMax = 12f;
        [SerializeField] private LayerMask hitLayers = Physics.DefaultRaycastLayers;

        [Header("Noise")]
        [SerializeField] private bool addNoise = true;
        [SerializeField] private float noiseStd = 0.02f;

        private ROSConnection _ros;
        private float _interval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _interval = 1f / publishHz;
            _ros.RegisterPublisher<LaserScanMsg>(topic);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer < _interval)
            {
                return;
            }

            _timer -= _interval;
            Scan();
        }

        private void Scan()
        {
            float[] ranges = new float[numSamples];
            float[] intensities = new float[numSamples];
            float angleStep = (angleMax - angleMin) / numSamples;

            for (int i = 0; i < numSamples; i++)
            {
                float rosAngle = angleMin + i * angleStep;
                float unityAngle = -rosAngle * Mathf.Rad2Deg;
                Vector3 dir = Quaternion.Euler(0f, unityAngle, 0f) * transform.forward;

                if (Physics.Raycast(transform.position, dir, out RaycastHit hit, rangeMax, hitLayers))
                {
                    float r = hit.distance;
                    if (addNoise)
                    {
                        r += Random.Range(-noiseStd, noiseStd);
                    }

                    ranges[i] = Mathf.Clamp(r, rangeMin, rangeMax);
                    intensities[i] = 1f;
                }
                else
                {
                    ranges[i] = float.PositiveInfinity;
                    intensities[i] = 0f;
                }
            }

            var msg = new LaserScanMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                angle_min = angleMin,
                angle_max = angleMax,
                angle_increment = angleStep,
                time_increment = 0f,
                scan_time = _interval,
                range_min = rangeMin,
                range_max = rangeMax,
                ranges = ranges,
                intensities = intensities,
            };

            _ros.Publish(topic, msg);
        }

        private void OnDrawGizmosSelected()
        {
            Gizmos.color = Color.green;
            int n = 36;
            float step = 360f / n;
            for (int i = 0; i < n; i++)
            {
                Vector3 dir = Quaternion.Euler(0f, i * step, 0f) * transform.forward;
                Gizmos.DrawRay(transform.position, dir * rangeMax);
            }
        }
    }
}
