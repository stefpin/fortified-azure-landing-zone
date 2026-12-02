<sub>[← Appendix C – FortiGate command cheat sheet](appendix-c-fortigate-command-cheat-sheet.md) · [Contents](README.md) · [Appendix E – References →](appendix-e-references.md)</sub>

# Appendix D – Glossary

| Term | Meaning in simple words |
|---|---|
| Active/Passive (A-P) | HA mode in which one FortiGate handles all traffic and the other waits to take over. |
| Automation stitch | FortiGate rule "when this event happens, run this action" (trigger + action); used by the fallback of [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form). |
| Availability zone (AZ) | A physically separate data centre inside one Azure region. Indonesia Central has 3. Putting the two FortiGates in different zones protects against a data-centre failure. |
| Azure Bastion | Azure service that opens RDP/SSH sessions in your browser, so VMs need no public IP. |
| Azure CLI / az | Command-line tool for Azure. Every az ... line in this runbook is an Azure CLI command. |
| Bastion Developer | Free Azure Bastion tier: one browser connection at a time to VMs in one VNet, no extra subnet. |
| BGP | Border Gateway Protocol – routers tell each other which networks they can reach. |
| ClickHouse | Very fast open-source analytics database, used by Contoso as SIEM storage. |
| Client VM | The Windows 11 VM in Southeast Asia that plays the internet user and the remote worker. |
| Cloud Shell | Browser-based command window in the Azure Portal. |
| Consumer group | A reader's own position in an event hub, so several readers don't disturb each other (the SIEM uses clickhouse). |
| Dead peer detection (DPD) | IPsec keep-alive check that brings a tunnel down when the other end stops answering. |
| DES | Data Encryption Standard – an old 56-bit cipher. The only IPsec cipher of the free FortiGate licence; not safe for real data. |
| Diagnostic setting | Azure setting that sends a resource’s logs to Log Analytics, Event Hubs or storage. |
| Event Hubs | Azure service that receives large streams of events; here it carries the Azure platform logs to the SIEM. |
| FGCP | FortiGate Clustering Protocol – Fortinet's HA protocol. It elects the active unit and copies the configuration and sessions to the other unit. |
| Firewall evidence | In the traffic visualizer: the FortiGate or FortiWeb log lines that match a running test and prove which policy allowed or blocked it. |
| Floating IP | Load-balancer option: the VM sees the load balancer’s IP as destination instead of its own IP. |
| FortiClient VPN | Fortinet's free VPN app for Windows, macOS and Linux. Remote users use it to open an IPsec tunnel to a FortiGate. |
| FortiCloud account | Fortinet's customer account. Each account can activate one free FortiGate licence. |
| FortiGate | Fortinet next-generation firewall (firewall, IPS, VPN, SD-WAN, routing). |
| FortiWeb | Fortinet web application firewall (WAF). |
| Governance automation | An automation that some enterprise subscriptions run to remove risky network rules. |
| HA (High Availability) | Two devices working as a pair so that one can take over if the other fails. |
| HA heartbeat | Messages the cluster units exchange to check that the other unit is alive; here sent directly (unicast) between the port1 addresses. |
| HA ports | A rule of an internal Azure load balancer that forwards every protocol and port – used when firewalls are the next hop. |
| HA uptime | How long a unit has been in the cluster. With override disabled the unit with the longer uptime stays active; diagnose sys ha reset-uptime sets it back to zero. |
| Health check (health probe) | The load balancer's regular test (here TCP 8008 every 5 seconds) that decides which back end receives traffic. |
| HMAC | A signature made with a shared secret key. The traffic agents accept only requests signed with the agent key, so nobody else can start tests. |
| Hub-and-spoke | Network design with one central "hub" VNet for shared security and several "spoke" VNets for workloads. |
| Implicit deny (policy 0) | The FortiGate's last, invisible rule: whatever no policy allows is dropped. Logged here because of fwpolicy-implicit-log. |
| IPsec | Standard for encrypted tunnels over the internet. |
| IPsec monitor | FortiGate page with every connected tunnel and dial-up user (Dashboard › Network › IPsec). |
| Kiosk mode (Grafana) | Full-screen dashboard without menus (?kiosk at the end of the URL; Esc leaves it). |
| Link monitor | FortiGate feature that pings an address and logs when it stops or starts answering. |
| Load balancer (ELB / ILB) | Azure service that spreads or steers traffic to VMs. ELB = external (public IP), ILB = internal (private IP). |
| logtraffic-start | FortiGate policy setting that writes a log line when a session starts, not only when it ends. |
| Managed identity | An identity in Microsoft Entra ID that Azure gives to a resource (here the ClickHouse VM), so it can sign in to other Azure services without a stored password or key. |
| Materialized view | A ClickHouse rule that transforms every new row of one table and writes it into another table. |
| Memory logging | The edge and VPN FortiGates keep their logs in memory (no log disk): new lines push old ones out, and a restart empties the list. |
| Mode Config | IKE feature that gives a VPN client its IP address, DNS server and routes. |
| NetBIOS | An old Windows naming protocol; Windows sends its broadcasts (UDP 137) into the VPN, and the FortiGate drops them. |
| NSG | Network security group – simple allow/deny rules on a subnet or network card. |
| One-arm | A firewall that receives and sends all traffic through the same network card (here port2). |
| Outbound rule | Rule of a public Azure load balancer that gives the back-end VMs internet access with the load balancer's public IP (TCP and UDP only). |
| PAYG / BYOL | Pay-as-you-go licence billed through Azure / bring-your-own licence bought from Fortinet. |
| Peering | A private connection between two Azure VNets. |
| Permanent trial licence | Fortinet's free FortiGate-VM licence: 1 vCPU, 2 GB, 3 interfaces/policies/routes, low encryption, no FortiGuard. |
| PMTU (path MTU) | The largest packet that fits the whole path. tracepath shows it drop to 1438 bytes where the IPsec tunnel adds its headers. |
| Private DNS zone | A DNS zone visible only inside linked VNets; makes service names resolve to private IPs. |
| Private endpoint | A private IP inside your VNet for an Azure PaaS service. |
| privatelink name | The extra DNS name (for example sql-lz-demo-&lt;suffix&gt;.privatelink.database.windows.net) that points a PaaS name to its private endpoint inside the network. |
| Probe | One test packet or request of the traffic visualizer: a ping, a TCP connection or an HTTP request. |
| Remote category | A web-filter category that a FortiGate creates from a threat feed (numbers 192–221); the profile can block it like a FortiGuard category. |
| Resource group | A folder for Azure resources; deleting it deletes its content. |
| Route table / UDR | User-defined routes that override Azure’s default routing (here: send everything to the FortiGate). |
| SD-WAN | Software-defined WAN – uses several internet links and picks the best one per application. |
| Serial console | A VM's text console in the Azure Portal; it works without any network access. |
| Server policy (FortiWeb) | FortiWeb's rule that ties a virtual server, a server pool and a protection profile together (here pol-app1 and pol-app2). |
| server-rst / client-rst | FortiGate log actions: the server or the client ended an allowed session with a TCP reset. |
| Setup wizard (FortiOS) | The screens FortiOS 7.6 shows at an admin's first GUI login (dashboard choice, patch upgrades, password). |
| SIEM | Security information and event management – central collection and analysis of security logs. |
| Spamhaus DROP | "Don't Route Or Peer" – a free list of IP ranges controlled by criminals, published by The Spamhaus Project. |
| Split tunnel | Only the networks the FortiGate sends to the client (here 10.4.0.0/14) go through the VPN; other traffic uses the normal internet connection. |
| Static route | A fixed routing rule: "send network X to next hop or tunnel Y". |
| Threat feed | A block list (sites, IP ranges, domains or file hashes) that a FortiGate downloads from a web server and refreshes automatically. |
| tlog (FortiWeb) | The traffic-log switch of a FortiWeb server policy. FortiWeb 7.0 and later log traffic only when it is on, in addition to the global switch. |
| tracepath / mtr | Linux tools that list the hops to a host, like traceroute. |
| Traffic agent | The small program on each demo machine that sends the visualizer's test traffic (TCP port 7799). |
| Traffic visualizer controller | The program on the jump VM that starts the tests, draws the path and reads the firewall evidence (http://localhost:8090). |
| Unnumbered tunnel | An IPsec tunnel interface without its own IP address; routes point at the interface. |
| UTC / WIB | Coordinated Universal Time / Western Indonesia Time (UTC+7, Jakarta). |
| vdom-exception | FortiGate setting that keeps chosen settings (here the interface addresses) out of the HA synchronisation. |
| VIP (FortiGate) | Virtual IP – destination NAT rule that maps a public address/port to a private one. |
| VNet | Azure virtual network – a private network in Azure. |
| WAF | Web application firewall – inspects HTTP traffic and blocks web attacks. |
| XAuth | Extended authentication: after the pre-shared key, the VPN user also logs in with a user name and password. |

---

<sub>[← Appendix C – FortiGate command cheat sheet](appendix-c-fortigate-command-cheat-sheet.md) · [Contents](README.md) · [Appendix E – References →](appendix-e-references.md)</sub>
