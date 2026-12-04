# Jenkins avec les outils du pipeline : Docker, kubectl et Python 3.12 (via uv).
FROM docker:29-cli AS docker-cli
FROM ghcr.io/astral-sh/uv:0.13.12 AS uv

FROM jenkins/jenkins:2.580.3-lts-jdk21
USER root
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY --from=uv /uv /usr/local/bin/uv

# kubectl, vérifié avec la somme publiée par Kubernetes.
ARG KUBECTL_VERSION=v1.37.3
RUN set -eu; \
    url="https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl"; \
    curl -fsSLo /usr/local/bin/kubectl "$url"; \
    echo "$(curl -fsSL "$url.sha256")  /usr/local/bin/kubectl" | sha256sum -c -; \
    chmod 0755 /usr/local/bin/kubectl

ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python
RUN uv python install 3.12.16

USER jenkins
COPY plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt
