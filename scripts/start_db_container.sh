#! /bin/sh

set -o errexit
set -o nounset

CONTAINER_NAME=dwca-db
HOST_PORT=5432
POSTGRES_VERSION=16
POSTGRES_DB=dwca
DATABASE_URL="postgresql://postgres@localhost:${HOST_PORT}/${POSTGRES_DB}"

echo

# Check if container is already running
if [ "$(docker ps -q -f name=$CONTAINER_NAME)" ]; then
    echo "Container $CONTAINER_NAME is already running"
else
    docker run -d -i --name $CONTAINER_NAME \
        -v "$(pwd)/db_data":/var/lib/postgresql/data \
        --restart always \
        -p $HOST_PORT:5432 \
        -e POSTGRES_HOST_AUTH_METHOD=trust \
        -e POSTGRES_DB=$POSTGRES_DB \
        postgres:$POSTGRES_VERSION
fi

echo
echo "Logs:"
docker logs $CONTAINER_NAME --tail 1
echo
docker ps -a --filter name=$CONTAINER_NAME
echo
echo "* Stop (and destroy) database with 'docker stop $CONTAINER_NAME' && 'docker remove $CONTAINER_NAME'"
echo
echo "Database connection string (DATABASE_URL for '--db-url' parameter): $DATABASE_URL"
echo
printf $DATABASE_URL
