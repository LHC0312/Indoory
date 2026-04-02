using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;
using BamBotSim.Sensors;

namespace BamBotSim.Sensors
{
    public class ImagePublisher : MonoBehaviour
    {
        [Header("ROS")]
        [SerializeField] private string topic = "/sim/camera/rgb";
        [SerializeField] private string frameId = "camera_optical_frame";
        [SerializeField] private float publishRateHz = 30f;

        [Header("Camera")]
        [SerializeField] private Camera targetCamera;
        [SerializeField] private int width = 1920;
        [SerializeField] private int height = 1080;

        private ROSConnection _ros;
        private RenderTexture _renderTexture;
        private Texture2D _texture2D;
        private float _publishInterval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _publishInterval = 1f / publishRateHz;

            _renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            _texture2D = new Texture2D(width, height, TextureFormat.RGB24, false);

            if (targetCamera == null)
            {
                targetCamera = GetComponent<Camera>();
            }

            if (targetCamera != null)
            {
                targetCamera.targetTexture = _renderTexture;
            }

            _ros.RegisterPublisher<ImageMsg>(topic);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer < _publishInterval)
            {
                return;
            }

            _timer -= _publishInterval;
            PublishImage();
        }

        private void PublishImage()
        {
            if (targetCamera == null)
            {
                return;
            }

            targetCamera.Render();

            RenderTexture prev = RenderTexture.active;
            RenderTexture.active = _renderTexture;

            _texture2D.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            _texture2D.Apply();

            RenderTexture.active = prev;

            byte[] rawBytes = _texture2D.GetRawTextureData<byte>().ToArray();

            var msg = new ImageMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                height = (uint)height,
                width = (uint)width,
                encoding = "rgb8",
                is_bigendian = 0,
                step = (uint)(width * 3),
                data = rawBytes,
            };

            _ros.Publish(topic, msg);
        }

        private void OnDestroy()
        {
            if (_renderTexture != null)
            {
                _renderTexture.Release();
            }
        }
    }
}
