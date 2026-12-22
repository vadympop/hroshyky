FROM postgres:18
RUN apt-get update \
    && apt-get install -y --no-install-recommends age ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=rclone/rclone:1 /usr/local/bin/rclone /usr/local/bin/rclone
COPY --chmod=755 backup.sh /usr/local/bin/backup
ENV RCLONE_CONFIG=/config/rclone.conf
ENTRYPOINT ["backup"]
CMD ["run"]
