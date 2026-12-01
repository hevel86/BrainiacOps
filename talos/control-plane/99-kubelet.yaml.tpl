$patch: delete
apiVersion: v1alpha1
kind: KubeletConfig
---
machine:
  kubelet:
    defaultRuntimeSeccompProfileEnabled: true
    disableManifestsDirectory: true
    extraMounts:
    - destination: /var/mnt/longhorn
      options:
      - bind
      - rshared
      - rw
      source: /var/mnt/longhorn
      type: bind
    image: {{ .Data.KUBELET_IMAGE | quote }}
