using System.Collections;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;

namespace BamBotSim.Elevator
{
    public class ElevatorButtonPanel : MonoBehaviour
    {
        [SerializeField] private int panelFloor = 1;
        [SerializeField] private bool isInternal;
        [SerializeField] private GameObject button1F;
        [SerializeField] private GameObject button2F;
        [SerializeField] private GameObject button3F;

        [Header("Layout")]
        [SerializeField] private float baseHeight = 1.1f;
        [SerializeField] private float buttonSpacing = 0.08f;

        private ROSConnection _ros;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            PositionButtons();
        }

        private void OnValidate()
        {
            PositionButtons();
        }

        private void PositionButtons()
        {
            GameObject[] buttons = { button1F, button2F, button3F };
            for (int i = 0; i < buttons.Length; i++)
            {
                if (buttons[i] == null)
                {
                    continue;
                }

                buttons[i].transform.localPosition = new Vector3(0f, baseHeight + i * buttonSpacing, 0f);
            }
        }

        public void PressButton(int targetFloor)
        {
            if (_ros == null)
            {
                _ros = ROSConnection.GetOrCreateInstance();
            }

            Debug.Log(
                $"[ElevatorPanel] {(isInternal ? "internal" : "external")} panel {panelFloor}F -> {targetFloor}F"
            );
            _ros.Publish("/elevator/call_floor", new Int32Msg(targetFloor));
            StartCoroutine(ButtonFeedback(GetButtonObject(targetFloor)));
        }

        public void Press1F()
        {
            PressButton(1);
        }

        public void Press2F()
        {
            PressButton(2);
        }

        public void Press3F()
        {
            PressButton(3);
        }

        private static IEnumerator ButtonFeedback(GameObject button)
        {
            if (button == null)
            {
                yield break;
            }

            var renderer = button.GetComponent<Renderer>();
            if (renderer == null)
            {
                yield break;
            }

            Color original = renderer.material.color;
            renderer.material.color = Color.yellow;
            yield return new WaitForSeconds(0.5f);
            renderer.material.color = original;
        }

        private GameObject GetButtonObject(int floor)
        {
            return floor switch
            {
                1 => button1F,
                2 => button2F,
                3 => button3F,
                _ => null,
            };
        }
    }
}
