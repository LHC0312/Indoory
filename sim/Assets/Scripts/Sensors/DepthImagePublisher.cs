using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Sensor;

namespace BamBotSim.Sensors
{
    public class DepthImagePublisher : MonoBehaviour
    {
        [SerializeField] private string topic = "/sim/camera/depth";
        [SerializeField] private string frameId = "camera_optical_frame";
        [SerializeField] private float publishRateHz = 30f;
        [SerializeField] private Camera depthCamera;
        [SerializeField] private int width = 640;
        [SerializeField] private int height = 480;

        private ROSConnection _ros;
        private RenderTexture _rt;
        private Texture2D _tex;
        private float _interval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _interval = 1f / publishRateHz;

            _rt = new RenderTexture(width, height, 24, RenderTextureFormat.RFloat);
            _tex = new Texture2D(width, height, TextureFormat.RFloat, false);

            if (depthCamera == null)
            {
                depthCamera = GetComponent<Camera>();
            }

            if (depthCamera != null)
            {
                depthCamera.targetTexture = _rt;
                depthCamera.depthTextureMode = DepthTextureMode.Depth;
            }

            _ros.RegisterPublisher<ImageMsg>(topic);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer < _interval)
            {
                return;
            }

            _timer -= _interval;
            PublishDepth();
        }

        private void PublishDepth()
        {
            if (depthCamera == null)
            {
                return;
            }

            depthCamera.Render();

            RenderTexture prev = RenderTexture.active;
            RenderTexture.active = _rt;
            _tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            _tex.Apply();
            RenderTexture.active = prev;

            byte[] raw = _tex.GetRawTextureData<byte>().ToArray();

            var msg = new ImageMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                height = (uint)height,
                width = (uint)width,
                encoding = "32FC1",
                is_bigendian = 0,
                step = (uint)(width * 4),
                data = raw,
            };

            _ros.Publish(topic, msg);
        }

        private void OnDestroy()
        {
            if (_rt != null)
            {
                _rt.Release();
            }
        }
    }
}
