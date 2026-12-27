#include <stdio.h>

int main()
{
    int a;
    printf("Ente first number : \n");
    scanf("%d", &a);
    int b;
    printf("Ente second number : \n");
    scanf("%d", &b);
    int c;
    printf("Ente Therd number : \n");
    scanf("%d", &c);
    if (a<b && b<c)
    {
        printf("%d is a Small number \n",a);
    }
    else if (b<a && a<c)
    {
               printf("%d is a Small number \n",b);
    }
    else if (b==a && a==c)
    {
               printf("All number is same\n");
    }
    else
        printf("%d is a Small number \n",c);
        


    return 0;
}