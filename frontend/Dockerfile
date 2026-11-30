# Stage 1: Base dependencies & optional dev target
FROM node:22-alpine AS base

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Development target (`docker build --target dev`)
FROM base AS dev
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

# Stage 2: Production static bundle builder
FROM base AS builder
RUN npx vite build

# Stage 3: Hardened static Nginx server (default production image)
FROM nginx:1.27-alpine AS production
COPY nginx.spa.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 5173
CMD ["nginx", "-g", "daemon off;"]
