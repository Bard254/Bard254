FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node . .
USER node
CMD ["node", "--test", "tests/benchmark.test.mjs"]
