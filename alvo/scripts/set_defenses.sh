#!/bin/sh
set -eu

if [ "$#" -ne 1 ] || [ "$1" != "--none" ]; then
    printf 'Usage: %s --none\n' "$0" >&2
    exit 2
fi

ln -sfnT /etc/nginx/mitigation/vulnerable.conf /etc/nginx/nginx.conf
nginx -t
nginx -s reload
