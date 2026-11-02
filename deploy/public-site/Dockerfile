FROM nginx:stable-alpine@sha256:0e52bd054126cdc040b1276c0af347aeb02a41b9cfe305d6094767ac30e97949
ENV PORT=8080
COPY default.conf.template /etc/nginx/templates/default.conf.template
COPY site/ /srv/joinpal/
EXPOSE 8080
