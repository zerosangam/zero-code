#include <stdio.h>

int main()
{
    int cp, sp;
    printf("Enter CP :\n");
    scanf("%d", &cp);
    printf("Enter SP : \n");
    scanf("%d", &sp);
    int profit = sp - cp;
    // int loss = cp - sp;
    float profitP = ((float)profit / cp) * 100;
    // float lossP = ((float)loss / cp) * 100;
    printf("%.2f % \n", profitP);
    // printf("%.2f % \n", lossP);
    return 0;
}