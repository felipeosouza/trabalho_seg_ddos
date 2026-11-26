#!/bin/sh
set -eu

ln -sfnT /etc/nginx/mitigation/vulnerable.conf /etc/nginx/nginx.conf
nginx -t

exec nginx -g 'daemon off;'
