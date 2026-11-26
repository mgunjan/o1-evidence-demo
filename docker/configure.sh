#!/bin/bash
# One-time configuration of the NETCONF target (run at image build).
set -euo pipefail
sysrepoctl -i /demo/yang/demo-nrcelldu.yang -p 666
sysrepoctl -c ietf-netconf-notifications -r on      # RFC 5277 replay of RFC 6470 events
sysrepoctl -c demo-nrcelldu -r on
for u in smo ops2; do useradd -m -s /bin/bash "$u"; echo "$u:${u}pass" | chpasswd; done

cat > /tmp/nacm.xml <<'X'
<nacm xmlns="urn:ietf:params:xml:ns:yang:ietf-netconf-acm">
  <enable-nacm>true</enable-nacm>
  <groups><group><name>operators</name><user-name>smo</user-name><user-name>ops2</user-name></group></groups>
  <rule-list><name>operators-all</name><group>operators</group>
    <rule><name>permit-all</name><module-name>*</module-name><access-operations>*</access-operations><action>permit</action></rule>
  </rule-list>
</nacm>
X
cat > /tmp/users.xml <<'X'
<netconf-server xmlns="urn:ietf:params:xml:ns:yang:ietf-netconf-server">
  <listen><endpoints><endpoint><name>default-ssh</name><ssh><ssh-server-parameters><client-authentication><users>
    <user><name>smo</name><keyboard-interactive xmlns="urn:cesnet:libnetconf2-netconf-server"><use-system-auth/></keyboard-interactive></user>
    <user><name>ops2</name><keyboard-interactive xmlns="urn:cesnet:libnetconf2-netconf-server"><use-system-auth/></keyboard-interactive></user>
  </users></client-authentication></ssh-server-parameters></ssh></endpoint></endpoints></listen>
</netconf-server>
X
for ds in startup running; do
  sysrepocfg --import=/tmp/nacm.xml -d $ds -m ietf-netconf-acm
done
sysrepocfg --edit=/tmp/users.xml -d startup -m ietf-netconf-server
echo "configured"
