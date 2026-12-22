FROM node:22-slim
WORKDIR /chain
COPY package.json package-lock.json ./
RUN npm install --no-audit --no-fund && node -e "require('@nomicfoundation/edr')"
COPY hardhat.config.js ./
COPY contracts ./contracts
EXPOSE 8545
# CHAIN_HOST=:: listens on IPv6 as well (Railway's private network); the default suits Docker Compose.
ENV CHAIN_HOST=0.0.0.0
CMD ["sh", "-c", "exec npx hardhat node --hostname \"$CHAIN_HOST\" --port \"${CHAIN_PORT:-8545}\""]
