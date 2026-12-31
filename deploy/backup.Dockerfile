# Backups: pg_dump and pg_restore (same version as the database) plus rclone to
# copy the attached files.
FROM postgres:18.7-alpine
RUN apk add --no-cache rclone
COPY backup/ /usr/local/bin/
RUN chmod +x /usr/local/bin/backup /usr/local/bin/restore /usr/local/bin/backup-loop
ENTRYPOINT []
CMD ["backup-loop"]
