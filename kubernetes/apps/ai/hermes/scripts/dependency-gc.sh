#!/bin/bash
set -eu
cd /opt/hermes
exec /opt/hermes/bin/hermes pm gc
