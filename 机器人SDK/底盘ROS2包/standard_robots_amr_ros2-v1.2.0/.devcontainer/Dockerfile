FROM nexus3.sr/pixi-dev:jammy-latest

ARG USERNAME=devuser
ARG USER_UID=1000
ARG USER_GID=$USER_UID

# Add user
RUN set -ex; \
# If conflict, delete it, we don't want a default user
    if [ $(getent passwd $USER_UID | cut -d: -f1) ]; then \
        OLD_USER=$(getent passwd $USER_UID | cut -d: -f1); \
        echo "Removing existing user $OLD_USER with UID $USER_UID"; \
        userdel -r $OLD_USER || userdel $OLD_USER; \
    fi; \
    if [ $(getent group $USER_GID | cut -d: -f1) ]; then \
        OLD_GROUP=$(getent group $USER_GID | cut -d: -f1); \
        echo "Removing existing group $OLD_GROUP with GID $USER_GID"; \
        groupdel $OLD_GROUP || true; \
    fi; \
# Create user
    groupadd --gid $USER_GID $USERNAME; \
    useradd --uid $USER_UID --gid $USER_GID -m $USERNAME -s /usr/bin/zsh; \
# Add sudoers permission
    mkdir -p /etc/sudoers.d; \
    echo $USERNAME ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/$USERNAME; \
    chmod 0440 /etc/sudoers.d/$USERNAME;

ENV ROS_DOMAIN_ID=1 \
    ROS_LOCALHOST_ONLY=1 \
    RCUTILS_COLORIZED_OUTPUT=1
