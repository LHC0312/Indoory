using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;

namespace BamBotSim.Sensors
{
    public class CameraInfoPublisher : MonoBehaviour
    {
        [SerializeField] private string topic = "/sim/camera/camera_info";
        [SerializeField] private string frameId = "camera_optical_frame";
        [SerializeField] private Camera srcCamera;
        [SerializeField] private int width = 1920;
        [SerializeField] private int height = 1080;

        private ROSConnection _ros;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            if (srcCamera == null)
            {
                srcCamera = GetComponentInParent<Camera>();
            }

            _ros.RegisterPublisher<CameraInfoMsg>(topic);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer < 1f)
            {
                return;
            }

            _timer -= 1f;
            Publish();
        }

        private void Publish()
        {
            if (srcCamera == null)
            {
                return;
            }

            float fovRad = srcCamera.fieldOfView * Mathf.Deg2Rad;
            float fy = (height / 2f) / Mathf.Tan(fovRad / 2f);
            float fx = fy;
            float cx = width / 2f;
            float cy = height / 2f;

            var msg = new CameraInfoMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                width = (uint)width,
                height = (uint)height,
                distortion_model = "plumb_bob",
                d = new double[] { 0, 0, 0, 0, 0 },
                k = new double[]
                {
                    fx, 0, cx,
                    0, fy, cy,
                    0, 0, 1,
                },
                r = new double[] { 1, 0, 0, 0, 1, 0, 0, 0, 1 },
                p = new double[]
                {
                    fx, 0, cx, 0,
                    0, fy, cy, 0,
                    0, 0, 1, 0,
                },
            };

            _ros.Publish(topic, msg);
        }
    }
}
