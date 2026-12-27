#include <stdio.h>
#include <math.h>

int main()
{
    int p, r, t;
    printf("Enter P : \n");
    scanf("%d", &p);
    printf("Enter R : \n");
    scanf("%d", &r);
    printf("Enter T : \n");
    scanf("%d", &t);
    int cb = p * pow((1 + r / 100), t);
    printf("Your total compunder intreast is : %d\n", cb);
    return 0;
}