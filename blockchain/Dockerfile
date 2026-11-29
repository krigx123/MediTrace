FROM node:22-slim
WORKDIR /chain
COPY package.json package-lock.json ./
RUN npm install --no-audit --no-fund && node -e "require('@nomicfoundation/edr')"
COPY hardhat.config.js ./
COPY contracts ./contracts
EXPOSE 8545
CMD ["npx", "hardhat", "node", "--hostname", "0.0.0.0"]
