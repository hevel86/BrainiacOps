apiVersion: v1alpha1
kind: ExtensionServiceConfig
name: nut-client
configFiles:
  - mountPath: /usr/local/etc/nut/upsmon.conf
    content: |
      MONITOR ups1500@batterypi.torquasmvo.internal 1 upsmon_remote {{ .Data.NUT_PASSWORD }} secondary
      SHUTDOWNCMD "/sbin/poweroff"
