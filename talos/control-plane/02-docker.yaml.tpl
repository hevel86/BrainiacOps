machine:
  registries:
    config:
      docker.io:
        auth:
          password: {{ .Data.DOCKER_PASSWORD | quote }}
          username: {{ .Data.DOCKER_USERNAME | quote }}
    mirrors:
      docker.io:
        endpoints:
        - https://registry-1.docker.io
