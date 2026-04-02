using System;
using System.Collections.Generic;
using UnityEngine;

namespace BamBotSim.Runtime
{
    /// <summary>
    /// Minimal main-thread dispatcher for ROS callbacks and background work.
    /// </summary>
    public class UnityMainThreadDispatcher : MonoBehaviour
    {
        private static readonly Queue<Action> PendingActions = new Queue<Action>();
        private static readonly object SyncRoot = new object();

        public static UnityMainThreadDispatcher Instance { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Bootstrap()
        {
            if (Instance != null)
            {
                return;
            }

            var obj = new GameObject("[Runtime]/UnityMainThreadDispatcher");
            DontDestroyOnLoad(obj);
            Instance = obj.AddComponent<UnityMainThreadDispatcher>();
        }

        public void Enqueue(Action action)
        {
            if (action == null)
            {
                return;
            }

            lock (SyncRoot)
            {
                PendingActions.Enqueue(action);
            }
        }

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }

            Instance = this;
            DontDestroyOnLoad(gameObject);
        }

        private void Update()
        {
            while (true)
            {
                Action action;
                lock (SyncRoot)
                {
                    if (PendingActions.Count == 0)
                    {
                        break;
                    }

                    action = PendingActions.Dequeue();
                }

                action?.Invoke();
            }
        }
    }
}
